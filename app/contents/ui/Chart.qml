import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

// A line over time. A null entry in points, or a null value, breaks the line.
ColumnLayout {
    id: chart
    property var points: []
    property string key
    property string title
    property string unit
    property real since: 0
    property real until: 1
    property string emptyText
    readonly property var values: points.filter(p => p !== null && p[key] !== null).map(p => p[key])
    readonly property bool empty: values.length === 0
    readonly property real low: empty ? 0 : key === "percent" ? 0 : Math.min(...values)
    readonly property real high: empty ? 1 : key === "percent" ? 100 : Math.max(...values)

    Layout.fillWidth: true
    spacing: 0

    PC3.Label {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignLeft
        text: chart.empty ? chart.title
              : chart.title + "  (\u2066" + chart.low + " – " + chart.high + " " + chart.unit + "\u2069)"
    }
    PC3.Label {
        visible: chart.empty
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignLeft
        opacity: 0.6
        text: chart.emptyText
    }
    Canvas {
        id: canvas
        visible: !chart.empty
        Layout.fillWidth: true
        implicitHeight: Kirigami.Units.gridUnit * 5
        Accessible.role: Accessible.Chart
        Accessible.name: chart.title
        onPaint: {
            const c = getContext("2d")
            c.reset()
            c.strokeStyle = Qt.alpha(Kirigami.Theme.textColor, 0.2)
            c.strokeRect(0.5, 0.5, width - 1, height - 1)
            c.strokeStyle = Kirigami.Theme.highlightColor
            c.fillStyle = Kirigami.Theme.highlightColor
            c.lineWidth = 2
            const span = Math.max(1, chart.until - chart.since)
            const range = chart.high - chart.low || 1
            let drawing = false
            c.beginPath()
            for (const point of chart.points) {
                if (point === null || point[chart.key] === null) {
                    drawing = false
                    continue
                }
                const x = 2 + (width - 4) * (point.ts - chart.since) / span
                const y = height - 3 - (height - 6) * (point[chart.key] - chart.low) / range
                if (drawing) c.lineTo(x, y)
                else c.moveTo(x, y)
                c.fillRect(x - 1, y - 1, 2, 2)
                drawing = true
            }
            c.stroke()
        }
    }
    onPointsChanged: canvas.requestPaint()
}

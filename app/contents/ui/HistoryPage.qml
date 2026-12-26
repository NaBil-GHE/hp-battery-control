import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

Page {
    id: page
    property var backend
    readonly property var past: backend.past
    readonly property var ranges: [1, 24, 168, 720]

    RowLayout {
        Layout.fillWidth: true
        PC3.ComboBox {
            Accessible.name: page.backend.t("Time range", "المدة")
            model: [page.backend.t("Last hour", "آخر ساعة"), page.backend.t("Last 24 hours", "آخر 24 ساعة"),
                    page.backend.t("Last 7 days", "آخر 7 أيام"), page.backend.t("Last 30 days", "آخر 30 يوماً")]
            currentIndex: Math.max(0, page.ranges.indexOf(page.backend.hours))
            onActivated: index => page.backend.loadHistory(page.ranges[index])
        }
        PC3.Button {
            icon.name: "view-refresh"
            text: page.backend.t("Refresh", "تحديث")
            onClicked: page.backend.loadHistory(page.backend.hours)
        }
        PC3.BusyIndicator { visible: page.backend.loadingHistory; running: visible }
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        visible: page.backend.config !== null && !page.backend.config.monitoring
        type: Kirigami.MessageType.Information
        text: page.backend.t("Background monitoring is off, so no new history is recorded. Turn it on in Settings.",
                             "المراقبة بالخلفية مطفأة، فما يتسجل شي جديد. شغلها من الإعدادات.")
    }

    Repeater {
        model: [
            { key: "percent", title: page.backend.t("Charge level", "مستوى الشحن"), unit: "%" },
            { key: "power_w", title: page.backend.t("Power", "القدرة"), unit: "W" },
            { key: "health", title: page.backend.t("Full-charge capacity against design", "السعة الكاملة مقابل التصميم"), unit: "%" },
            { key: "temperature_c", title: page.backend.t("Temperature", "الحرارة"), unit: "°C" }
        ]
        delegate: Chart {
            required property var modelData
            key: modelData.key
            title: modelData.title
            unit: modelData.unit
            points: page.past ? page.past.points : []
            since: page.past ? page.past.since : 0
            until: page.past ? page.past.until : 1
            emptyText: page.backend.t("No data for this period", "ما فيه بيانات لهذي المدة")
        }
    }

    Section { text: page.backend.t("Observed in this period", "المرصود في هذي المدة") }
    InfoRow { label: page.backend.t("Average discharge", "متوسط التفريغ"); value: page.backend.shown(page.past?.average_discharge_w, " W") }
    InfoRow { label: page.backend.t("Average charging", "متوسط الشحن"); value: page.backend.shown(page.past?.average_charge_w, " W") }
    InfoRow {
        label: page.backend.t("Full runtime, scaled from observed use", "مدة التشغيل الكاملة حسب الاستخدام المرصود")
        value: page.backend.duration(page.past?.observed_full_runtime_min)
    }
    InfoRow {
        label: page.backend.t("Average charging session", "متوسط جلسة الشحن")
        value: page.backend.duration(page.past?.average_charge_session_min)
    }

    Section { text: page.backend.t("Recent sessions", "آخر الجلسات") }
    Repeater {
        model: page.past ? page.past.sessions.slice().reverse().slice(0, 8) : []
        delegate: InfoRow {
            required property var modelData
            label: Qt.formatDateTime(new Date(modelData.start * 1000), "MM-dd hh:mm") + "  "
                   + page.backend.statusText(modelData.kind)
            value: "\u2066" + modelData.start_percent + "% → " + modelData.end_percent + "% · "
                   + Math.round(modelData.seconds / 60) + " min\u2069"
        }
    }

    RowLayout {
        Layout.topMargin: Kirigami.Units.largeSpacing
        PC3.Button { icon.name: "document-export"; text: page.backend.t("Export CSV", "صدّر CSV"); onClicked: page.backend.exportData("csv") }
        PC3.Button { icon.name: "document-export"; text: page.backend.t("Export JSON", "صدّر JSON"); onClicked: page.backend.exportData("json") }
    }
}

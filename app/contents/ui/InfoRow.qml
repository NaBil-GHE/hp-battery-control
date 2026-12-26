import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

RowLayout {
    property string label
    property string value
    Layout.fillWidth: true
    spacing: Kirigami.Units.largeSpacing
    Accessible.role: Accessible.StaticText
    Accessible.name: label + ": " + value
    PC3.Label { text: parent.label; opacity: 0.7; Layout.alignment: Qt.AlignTop }
    // The value takes the rest of the row. A width computed from the row's own
    // width makes the layout recurse.
    PC3.Label {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignRight // mirrored to the left
        wrapMode: Text.Wrap
        text: parent.value
    }
}

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

ColumnLayout {
    id: view
    property var backend
    readonly property var info: backend.info
    spacing: Kirigami.Units.smallSpacing

    Kirigami.Heading {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignLeft
        text: view.info ? view.backend.shown(view.info.capacity_percent, "%") : "—"
    }
    InfoRow {
        label: view.backend.t("State", "الحالة")
        value: view.info ? view.backend.statusText(view.info.status) : "—"
    }
    InfoRow { label: view.backend.t("Power", "القدرة"); value: view.backend.shown(view.info?.battery_power_w, " W") }
    InfoRow { label: view.backend.t("Health", "الصحة"); value: view.backend.shown(view.info?.health_percent, "%") }
    InfoRow {
        label: view.backend.t("Profile", "الوضع")
        value: view.info ? view.backend.profileTitle(view.info.profile) : "—"
    }
    Item { Layout.fillHeight: true }
    PC3.Button {
        Layout.fillWidth: true
        icon.name: "window-new"
        text: view.backend.t("Open Battery Control", "افتح التحكم بالبطارية")
        onClicked: view.backend.openApp()
    }
}

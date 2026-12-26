import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import "."

Page {
    id: page
    property var backend
    readonly property var info: backend.info

    PC3.BusyIndicator {
        Layout.alignment: Qt.AlignHCenter
        visible: page.info === null && page.backend.statusError === ""
        running: visible
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing
        Kirigami.Icon {
            implicitWidth: Kirigami.Units.iconSizes.huge
            implicitHeight: Kirigami.Units.iconSizes.huge
            source: BatteryIcon.name(page.info)
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            Kirigami.Heading {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
                text: page.info ? page.backend.shown(page.info.capacity_percent, "%") : "—"
            }
            PC3.Label {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
                text: page.info ? page.backend.statusText(page.info.status) + " · "
                                  + page.backend.adapterText(page.info.ac_online) : ""
            }
            PC3.Label {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
                opacity: 0.6
                text: page.info ? [page.info.device.vendor, page.info.device.product].filter(x => x).join(" · ") : ""
            }
        }
    }
    PC3.ProgressBar {
        Layout.fillWidth: true
        from: 0
        to: 100
        value: page.info?.capacity_percent ?? 0
        Accessible.name: page.backend.t("Charge level", "مستوى الشحن")
    }

    Section { text: page.backend.t("Now", "الآن") }
    InfoRow {
        label: page.info?.status === "Charging" ? page.backend.t("Time to full (estimate)", "وقت الامتلاء (تقديري)")
                                                : page.backend.t("Time left (estimate)", "الوقت المتبقي (تقديري)")
        value: page.backend.duration(page.info?.time_remaining_min)
    }
    InfoRow { label: page.backend.t("Power rate", "معدل القدرة"); value: page.backend.shown(page.info?.battery_power_w, " W") }
    InfoRow { label: page.backend.t("Voltage", "الجهد"); value: page.backend.shown(page.info?.voltage_v, " V") }
    InfoRow { label: page.backend.t("Temperature", "الحرارة"); value: page.backend.shown(page.info?.temperature_c, " °C") }

    Section { text: page.backend.t("Capacity and wear", "السعة والتآكل") }
    Repeater {
        model: page.info ? page.info.batteries : []
        delegate: ColumnLayout {
            id: battery
            required property var modelData
            readonly property bool charge: modelData.charge_full_mah !== null
            Layout.fillWidth: true
            function amount(part) {
                return page.backend.shown(charge ? modelData["charge_" + part + "_mah"]
                                                 : modelData["energy_" + part + "_wh"],
                                          charge ? " mAh" : " Wh")
            }
            Section {
                visible: page.info.batteries.length > 1
                text: battery.modelData.name + " · " + page.backend.shown(battery.modelData.capacity_percent, "%")
            }
            InfoRow { label: page.backend.t("Health", "الصحة"); value: page.backend.shown(battery.modelData.health_percent, "%") }
            InfoRow { label: page.backend.t("Now", "الحالي"); value: battery.amount("now") }
            InfoRow { label: page.backend.t("Full charge", "الامتلاء الكامل"); value: battery.amount("full") }
            InfoRow { label: page.backend.t("Design", "التصميم"); value: battery.amount("full_design") }
            InfoRow { label: page.backend.t("Cycles", "دورات الشحن"); value: page.backend.shown(battery.modelData.cycle_count) }
        }
    }
}

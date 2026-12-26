import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    // Root-owned copy installed by install.sh. Never point this at a user-writable file.
    readonly property string helper: "/usr/local/libexec/hp-battery-control"
    readonly property string statusCommand: helper + " status --json"

    property var info: null
    property bool busy: false
    property string message: ""
    property bool failed: false
    property bool needsReboot: false

    preferredRepresentation: fullRepresentation

    function run(command) {
        executable.connectSource(command)
    }

    // Opens KDE's own confirmation screen; nothing restarts without a second click.
    readonly property string rebootCommand: "qdbus6 org.kde.LogoutPrompt /LogoutPrompt org.kde.LogoutPrompt.promptReboot"

    // Only fixed strings ever reach the command line.
    function change(action) {
        busy = true
        message = ""
        run("pkexec " + helper + " " + action)
    }

    P5Support.DataSource {
        id: executable
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            const code = data["exit code"]
            if (source === root.statusCommand) {
                try {
                    root.info = JSON.parse(data.stdout)
                } catch (e) {
                    root.info = null
                    root.failed = true
                    root.message = "تعذرت قراءة البطارية. شغّل install.sh أولاً."
                }
                return
            }
            if (source === root.rebootCommand) {
                if (code !== 0) {
                    root.failed = true
                    root.message = "تعذر فتح نافذة إعادة التشغيل."
                }
                return
            }
            root.busy = false
            root.failed = code !== 0
            if (code === 0)
                root.needsReboot = true
            if (code === 0)
                root.message = "تم. أعد تشغيل الجهاز ليُطبَّق الوضع."
            else if (code === 126 || code === 127)
                root.message = "ما تغير شي: لم تكتمل المصادقة."
            else
                root.message = String(data.stderr).trim()
            root.run(root.statusCommand)
        }
    }

    Timer {
        interval: 5000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: root.run(root.statusCommand)
    }

    fullRepresentation: Item {
        id: page
        Layout.minimumWidth: Kirigami.Units.gridUnit * 22
        Layout.minimumHeight: column.implicitHeight + Kirigami.Units.largeSpacing * 4
        Layout.preferredWidth: Kirigami.Units.gridUnit * 24
        Layout.preferredHeight: Layout.minimumHeight
        LayoutMirroring.enabled: true
        LayoutMirroring.childrenInherit: true

        function shown(value, unit) {
            return value === null || value === undefined ? "؟" : "\u2066" + value + unit + "\u2069"
        }
        function state(info) {
            if (!info) return ""
            const names = { "Charging": "يشحن", "Discharging": "يفرّغ",
                            "Not charging": "لا يشحن", "Full": "ممتلئة" }
            return (names[info.status] || info.status) + " · "
                   + (info.ac_online ? "على الشاحن" : "على البطارية")
        }
        function batteryIcon(info) {
            if (!info) return "battery-missing"
            const level = String(Math.round(info.capacity_percent / 10) * 10).padStart(3, "0")
            return "battery-" + level + (info.status === "Charging" ? "-charging" : "")
        }

        component Card: Rectangle {
            radius: Kirigami.Units.cornerRadius * 2
            color: Qt.alpha(Kirigami.Theme.textColor, 0.05)
            border.width: 1
            border.color: Qt.alpha(Kirigami.Theme.textColor, 0.1)
        }

        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: Kirigami.Units.largeSpacing * 2 }
            spacing: Kirigami.Units.largeSpacing

            Card {
                Layout.fillWidth: true
                implicitHeight: summary.implicitHeight + Kirigami.Units.largeSpacing * 4
                ColumnLayout {
                    id: summary
                    anchors { fill: parent; margins: Kirigami.Units.largeSpacing * 2 }
                    spacing: Kirigami.Units.largeSpacing
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            implicitWidth: Kirigami.Units.iconSizes.huge
                            implicitHeight: Kirigami.Units.iconSizes.huge
                            source: page.batteryIcon(root.info)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            PC3.Label {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignLeft // mirrored to the right
                                font.pointSize: Kirigami.Theme.defaultFont.pointSize * 2.6
                                font.bold: true
                                text: root.info ? page.shown(root.info.capacity_percent, "%") : "…"
                            }
                            PC3.Label { Layout.fillWidth: true; opacity: 0.7; text: page.state(root.info) }
                        }
                    }
                    PC3.ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: 100
                        value: root.info ? root.info.capacity_percent : 0
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.largeSpacing
                uniformCellSizes: true
                Repeater {
                    model: [
                        { title: "القدرة", value: root.info ? page.shown(root.info.battery_power_w, " W") : "…" },
                        { title: "الصحة", value: root.info ? page.shown(root.info.health_percent, "%") : "…" },
                        { title: "الدورات", value: root.info ? page.shown(root.info.cycle_count, "") : "…" }
                    ]
                    delegate: Card {
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: tile.implicitHeight + Kirigami.Units.largeSpacing * 2
                        ColumnLayout {
                            id: tile
                            anchors.centerIn: parent
                            spacing: 0
                            Kirigami.Heading { Layout.alignment: Qt.AlignHCenter; level: 3; text: modelData.value }
                            PC3.Label { Layout.alignment: Qt.AlignHCenter; opacity: 0.6; font: Kirigami.Theme.smallFont; text: modelData.title }
                        }
                    }
                }
            }

            Kirigami.Heading {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.smallSpacing
                horizontalAlignment: Text.AlignLeft
                level: 4
                text: "وضع البطارية"
            }

            Repeater {
                model: [
                    { key: "health", icon: "emblem-favorite-symbolic", title: "حفاظ على البطارية", note: "يوقف الشحن قرب 80% (لم نختبره على جهازك بعد)" },
                    { key: "automatic", icon: "configure", title: "تلقائي (HP)", note: "إعداد الجهاز الأصلي" },
                    { key: "capacity", icon: "battery-100", title: "أقصى سعة", note: "أطول تشغيل على البطارية" }
                ]
                delegate: PC3.AbstractButton {
                    id: option
                    required property var modelData
                    readonly property bool selected: root.info !== null && root.info.profile === modelData.key
                    Layout.fillWidth: true
                    padding: Kirigami.Units.largeSpacing
                    enabled: root.info !== null && !root.busy && !root.info.write_blocked
                    Accessible.name: modelData.title
                    onClicked: if (!selected) root.change("profile " + modelData.key)

                    background: Card {
                        color: option.selected ? Qt.alpha(Kirigami.Theme.highlightColor, 0.18)
                                               : Qt.alpha(Kirigami.Theme.textColor, option.hovered ? 0.1 : 0.05)
                        border.color: option.selected || option.visualFocus ? Kirigami.Theme.highlightColor
                                                                           : Qt.alpha(Kirigami.Theme.textColor, 0.1)
                    }
                    contentItem: RowLayout {
                        spacing: Kirigami.Units.largeSpacing
                        Kirigami.Icon {
                            implicitWidth: Kirigami.Units.iconSizes.medium
                            implicitHeight: Kirigami.Units.iconSizes.medium
                            source: option.modelData.icon
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            PC3.Label { Layout.fillWidth: true; font.bold: option.selected; text: option.modelData.title }
                            PC3.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                opacity: 0.6
                                font: Kirigami.Theme.smallFont
                                text: option.modelData.note
                            }
                        }
                        Kirigami.Icon {
                            implicitWidth: Kirigami.Units.iconSizes.small
                            implicitHeight: Kirigami.Units.iconSizes.small
                            source: "checkmark"
                            opacity: option.selected ? 1 : 0
                        }
                    }
                }
            }

            PC3.BusyIndicator { Layout.alignment: Qt.AlignHCenter; visible: root.busy; running: root.busy }
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: root.info !== null && root.info.write_blocked
                type: Kirigami.MessageType.Warning
                text: "التغيير مقفل: هذا الـ kernel فيه خلل. أقلع على 7.0.0-45 أو أحدث."
            }
            Kirigami.InlineMessage {
                Layout.fillWidth: true
                visible: root.message !== ""
                type: root.failed ? Kirigami.MessageType.Error : Kirigami.MessageType.Positive
                text: root.message
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: Kirigami.Units.smallSpacing
                spacing: Kirigami.Units.largeSpacing
                uniformCellSizes: true
                PC3.Button {
                    Layout.fillWidth: true
                    icon.name: "edit-undo"
                    text: "رجّع الإعداد الأصلي"
                    enabled: root.info !== null && root.info.restorable && !root.busy && !root.info.write_blocked
                    onClicked: root.change("restore")
                }
                PC3.Button {
                    Layout.fillWidth: true
                    icon.name: "system-reboot"
                    text: "إعادة تشغيل"
                    highlighted: root.needsReboot
                    enabled: !root.busy
                    onClicked: root.run(root.rebootCommand)
                }
            }
        }
    }
}

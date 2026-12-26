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

    preferredRepresentation: fullRepresentation

    function run(command) {
        executable.connectSource(command)
    }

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
            root.busy = false
            root.failed = code !== 0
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
        Layout.minimumWidth: Kirigami.Units.gridUnit * 20
        Layout.minimumHeight: column.implicitHeight + Kirigami.Units.largeSpacing * 2
        Layout.preferredWidth: Kirigami.Units.gridUnit * 22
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

        ColumnLayout {
            id: column
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: Kirigami.Units.largeSpacing }
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Heading {
                Layout.fillWidth: true
                level: 1
                horizontalAlignment: Text.AlignLeft // mirrored to the right
                text: root.info ? page.shown(root.info.capacity_percent, "%") : "…"
            }
            PC3.Label { Layout.fillWidth: true; text: page.state(root.info) }
            PC3.ProgressBar {
                Layout.fillWidth: true
                from: 0
                to: 100
                value: root.info ? root.info.capacity_percent : 0
            }
            PC3.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                opacity: 0.7
                visible: root.info !== null
                text: root.info ? "القدرة " + page.shown(root.info.battery_power_w, " W")
                        + " · الصحة " + page.shown(root.info.health_percent, "%")
                        + " · الدورات " + page.shown(root.info.cycle_count, "") : ""
            }

            Kirigami.Separator { Layout.fillWidth: true; Layout.topMargin: Kirigami.Units.largeSpacing }
            Kirigami.Heading { Layout.fillWidth: true; level: 3; text: "وضع البطارية" }

            Repeater {
                model: [
                    { key: "health", title: "حفاظ على البطارية", note: "يوقف الشحن قرب 80% (لم نختبره على جهازك بعد)" },
                    { key: "automatic", title: "تلقائي (HP)", note: "إعداد الجهاز الأصلي" },
                    { key: "capacity", title: "أقصى سعة", note: "أطول تشغيل على البطارية" }
                ]
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 0
                    PC3.RadioButton {
                        text: modelData.title
                        checked: root.info !== null && root.info.profile === modelData.key
                        enabled: root.info !== null && !root.busy && !root.info.write_blocked
                        autoExclusive: false
                        // The check mark follows the firmware, not the click.
                        onClicked: {
                            checked = Qt.binding(() => root.info !== null && root.info.profile === modelData.key)
                            if (root.info.profile !== modelData.key)
                                root.change("profile " + modelData.key)
                        }
                    }
                    PC3.Label {
                        Layout.fillWidth: true
                        Layout.leftMargin: Kirigami.Units.gridUnit * 2
                        wrapMode: Text.Wrap
                        opacity: 0.6
                        font: Kirigami.Theme.smallFont
                        text: modelData.note
                    }
                }
            }

            PC3.Button {
                Layout.topMargin: Kirigami.Units.largeSpacing
                icon.name: "edit-undo"
                text: "رجّع الإعداد الأصلي"
                enabled: root.info !== null && root.info.restorable && !root.busy && !root.info.write_blocked
                onClicked: root.change("restore")
            }
            PC3.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                visible: root.info !== null && root.info.write_blocked
                color: Kirigami.Theme.negativeTextColor
                text: "التغيير مقفل: هذا الـ kernel فيه خلل. أقلع على 7.0.0-45 أو أحدث."
            }
            PC3.BusyIndicator { visible: root.busy; running: root.busy }
            PC3.Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                visible: root.message !== ""
                color: root.failed ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.positiveTextColor
                text: root.message
            }
        }
    }
}

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

Page {
    id: page
    property var backend
    readonly property var info: backend.info
    // What the user picked, until it is applied; otherwise the current profile.
    property string picked: ""
    readonly property string selected: picked || info?.profile || ""
    readonly property bool writable: info !== null && !info.write_blocked && !backend.busy

    function available(key) {
        return info !== null && info.available_profiles.indexOf(key) !== -1
    }

    InfoRow {
        label: page.backend.t("Current profile", "الوضع الحالي")
        value: page.info ? page.backend.profileTitle(page.info.profile) : "—"
    }
    InfoRow {
        label: page.backend.t("Verification", "التحقق")
        value: {
            const change = page.info?.last_change
            if (!change) return page.backend.t("No change recorded", "ما فيه تغيير مسجل")
            if (change.verification === "pending_restart") return page.backend.t("Waiting for a restart", "بانتظار إعادة التشغيل")
            if (change.verification === "confirmed") return page.backend.t("Still set after restart", "باقٍ بعد إعادة التشغيل")
            return page.backend.t("Differs from what was requested", "يختلف عن المطلوب")
        }
    }

    Section { text: page.backend.t("Choose a profile", "اختر وضعاً") }
    Repeater {
        model: [
            { key: "automatic", note: page.backend.t("HP decides how to charge.", "إتش بي تقرر طريقة الشحن.") },
            { key: "health", note: page.backend.t("Meant to reduce wear by charging less than full. The effect has not been verified on real hardware.",
                                                  "المقصود تقليل التآكل بشحن أقل من الكامل. الأثر لم يُتحقق منه على جهاز حقيقي.") },
            { key: "capacity", note: page.backend.t("Longest time on battery.", "أطول تشغيل على البطارية.") }
        ]
        delegate: ColumnLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: 0
            visible: page.info === null || page.available(modelData.key)
            PC3.RadioButton {
                objectName: modelData.key
                function chosen() { return page.selected === modelData.key }
                Layout.fillWidth: true
                text: page.backend.profileTitle(modelData.key)
                checked: chosen()
                enabled: page.writable && page.available(modelData.key)
                onClicked: {
                    page.picked = modelData.key
                    checked = Qt.binding(chosen)
                }
            }
            PC3.Label {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.gridUnit * 2
                Layout.rightMargin: Kirigami.Units.gridUnit * 2
                horizontalAlignment: Text.AlignLeft
                wrapMode: Text.Wrap
                opacity: 0.7
                font: Kirigami.Theme.smallFont
                text: modelData.note
            }
        }
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        visible: page.info !== null && page.info.write_blocked
        type: Kirigami.MessageType.Warning
        text: page.backend.t("Changes are locked: this kernel is not verified to be free of CVE-2026-138829. Verified: Ubuntu 7.0.0-45 or newer 7.0.0.",
                             "التغيير مقفل: لم نتأكد أن هذا الـ kernel خالٍ من CVE-2026-138829. المُتحقق منه: Ubuntu 7.0.0-45 أو أحدث.")
    }
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        visible: page.info !== null && page.info.available_profiles.length === 0
        type: Kirigami.MessageType.Information
        text: page.backend.t("This computer offers no profile this tool can change. Monitoring still works.",
                             "هذا الجهاز ما فيه وضع تقدر الأداة تغيره. المراقبة تشتغل عادي.")
    }

    PC3.BusyIndicator { Layout.alignment: Qt.AlignHCenter; visible: page.backend.busy; running: visible }
    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.smallSpacing
        PC3.Button {
            icon.name: "dialog-ok-apply"
            text: page.backend.t("Apply", "طبّق")
            enabled: page.writable && page.selected !== "" && page.selected !== page.info.profile
            onClicked: { page.backend.apply(page.selected); page.picked = "" }
        }
        PC3.Button {
            icon.name: "edit-undo"
            text: page.backend.t("Restore original", "رجّع الأصلي")
            enabled: page.writable && page.info.restorable
            onClicked: { page.picked = ""; page.backend.restore() }
        }
        Item { Layout.fillWidth: true }
        PC3.Button {
            icon.name: "system-reboot"
            text: page.backend.t("Restart…", "إعادة تشغيل…")
            highlighted: page.info?.last_change?.verification === "pending_restart"
            enabled: !page.backend.busy
            onClicked: page.backend.reboot()
        }
    }
}

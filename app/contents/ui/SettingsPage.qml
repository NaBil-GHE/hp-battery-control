import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

Page {
    id: page
    property var backend
    readonly property var config: backend.config

    component Choice: RowLayout {
        id: choice
        property string label
        property string key
        property var options // [[value, text], ...]
        Layout.fillWidth: true
        PC3.Label { text: choice.label; Layout.fillWidth: true; horizontalAlignment: Text.AlignLeft }
        PC3.ComboBox {
            Accessible.name: choice.label
            model: choice.options.map(o => o[1])
            objectName: choice.key
            // A click replaces a binding, so put it back: the control always
            // shows what is stored, also when a change fails or is reset.
            function stored() { return page.config ? choice.options.findIndex(o => o[0] === page.config[choice.key]) : -1 }
            currentIndex: stored()
            enabled: page.config !== null
            onActivated: index => {
                page.backend.setConfig(choice.key, choice.options[index][0])
                currentIndex = Qt.binding(stored)
            }
        }
    }
    component Toggle: PC3.CheckBox {
        id: toggle
        property string key
        objectName: key
        function stored() { return page.config ? page.config[key] : false }
        Layout.fillWidth: true
        checked: stored()
        enabled: page.config !== null
        onToggled: {
            const wanted = checked
            checked = Qt.binding(stored)
            page.backend.setConfig(toggle.key, wanted)
        }
    }
    function values(list, unit) {
        return list.map(v => [v, v === 0 ? backend.t("Off", "مطفأ") : "\u2066" + v + unit + "\u2069"])
    }

    Section { text: page.backend.t("General", "عام") }
    Choice { label: page.backend.t("Language", "اللغة"); key: "language"
             options: [["auto", page.backend.t("System", "حسب النظام")], ["ar", "العربية"], ["en", "English"]] }
    Choice { label: page.backend.t("Refresh the window every", "تحديث النافذة كل"); key: "refresh_seconds"
             options: page.values([2, 5, 10, 30, 60], " s") }

    Section { text: page.backend.t("Background monitoring", "المراقبة بالخلفية") }
    PC3.CheckBox {
        function stored() { return page.config ? page.config.monitoring : false }
        Layout.fillWidth: true
        text: page.backend.t("Record history when this window is closed", "سجّل البيانات حتى والنافذة مسكرة")
        checked: stored()
        enabled: page.config !== null
        onToggled: {
            const wanted = checked
            checked = Qt.binding(stored)
            page.backend.setMonitoring(wanted)
        }
    }
    Choice { label: page.backend.t("Sample every", "قراءة كل"); key: "interval_seconds"
             options: page.values([30, 60, 120, 300, 600], " s") }
    Choice { label: page.backend.t("Keep history for", "احتفظ بالسجل"); key: "retention_days"
             options: page.values([7, 30, 90, 365], " d") }

    Section { text: page.backend.t("Notifications", "التنبيهات") }
    PC3.Label {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignLeft
        wrapMode: Text.Wrap
        opacity: 0.7
        text: page.backend.t("Sent by background monitoring. They do not stop or limit charging.",
                             "ترسلها المراقبة بالخلفية. ما توقف الشحن ولا تحدده.")
    }
    Toggle { key: "notifications"; text: page.backend.t("Show notifications", "أظهر التنبيهات") }
    Toggle { key: "notify_charging"; text: page.backend.t("Charging started or stopped", "بدء وتوقف الشحن") }
    Toggle { key: "notify_profile"; text: page.backend.t("Restart needed and verification", "إعادة التشغيل والتحقق") }
    Choice { label: page.backend.t("Low battery at", "تنبيه انخفاض عند"); key: "notify_low_percent"
             options: page.values([0, 10, 15, 20, 30], "%") }
    Choice { label: page.backend.t("High level at", "تنبيه ارتفاع عند"); key: "notify_high_percent"
             options: page.values([0, 80, 90, 100], "%") }
    Choice { label: page.backend.t("Wait before repeating", "لا تكرر قبل"); key: "cooldown_minutes"
             options: page.values([5, 30, 60, 240], " min") }

    Section { text: page.backend.t("Tray and panel", "الصينية واللوحة") }
    PC3.Label {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignLeft
        wrapMode: Text.Wrap
        opacity: 0.7
        text: page.backend.t("Add it from the system tray settings or with Add Widgets. Remove it there to quit it.",
                             "أضفها من إعدادات صينية النظام أو من إضافة الودجات. وإزالتها من هناك تنهيها.")
    }

    RowLayout {
        Layout.topMargin: Kirigami.Units.largeSpacing
        PC3.Button { icon.name: "edit-reset"; text: page.backend.t("Reset settings", "أعد ضبط الإعدادات"); onClicked: page.backend.resetConfig() }
        PC3.Button { icon.name: "edit-delete"; text: page.backend.t("Delete history", "احذف السجل"); onClicked: confirm.visible = true }
    }
    Kirigami.InlineMessage {
        id: confirm
        Layout.fillWidth: true
        type: Kirigami.MessageType.Warning
        text: page.backend.t("Delete all recorded history? This cannot be undone.",
                             "حذف كل السجل؟ ما يمكن التراجع.")
        actions: [
            Kirigami.Action { text: page.backend.t("Delete", "احذف"); icon.name: "edit-delete"
                              onTriggered: { page.backend.clearHistory(); confirm.visible = false } },
            Kirigami.Action { text: page.backend.t("Cancel", "إلغاء"); onTriggered: confirm.visible = false }
        ]
    }
}

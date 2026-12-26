import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

Page {
    id: page
    property var backend
    readonly property var d: backend.diagnostics

    function stateText(value) {
        const names = {
            "supported": backend.t("Supported", "مدعوم"), "unsupported": backend.t("Unsupported", "غير مدعوم"),
            "read_only": backend.t("Read-only", "قراءة فقط"), "unknown": backend.t("Unknown", "غير معروف"),
            "blocked_for_safety": backend.t("Blocked for safety", "محجوب للأمان"),
            "requires_authorization": backend.t("Needs your password", "يحتاج كلمة السر"),
            "pending_verification": backend.t("Waiting for verification", "بانتظار التحقق")
        }
        return names[value] || value || "—"
    }

    PC3.BusyIndicator { Layout.alignment: Qt.AlignHCenter; visible: page.d === null; running: visible }

    Section { text: page.backend.t("System", "النظام") }
    InfoRow { label: page.backend.t("Computer", "الجهاز"); value: page.backend.shown(page.d?.device.product) }
    InfoRow { label: "BIOS"; value: page.backend.shown(page.d?.device.bios_version) }
    InfoRow { label: page.backend.t("Distribution", "التوزيعة"); value: page.backend.shown(page.d?.distribution) }
    InfoRow { label: "Kernel"; value: page.backend.shown(page.d?.kernel) }
    InfoRow { label: "hp_bioscfg"; value: page.d ? (page.d.drivers.hp_bioscfg ? page.backend.t("Loaded", "محمّل") : page.backend.t("Not loaded", "غير محمّل")) : "—" }

    Section { text: page.backend.t("Capabilities", "القدرات") }
    InfoRow { label: page.backend.t("Monitoring", "المراقبة"); value: page.stateText(page.d?.states.monitoring) }
    InfoRow { label: page.backend.t("Changing the profile", "تغيير الوضع"); value: page.stateText(page.d?.states.profile_write) }
    InfoRow { label: page.backend.t("Charge thresholds", "حدود الشحن"); value: page.stateText(page.d?.states.charge_thresholds) }
    InfoRow { label: page.backend.t("Bypass charging", "تجاوز الشحن"); value: page.stateText(page.d?.states.bypass_charging) }
    InfoRow { label: page.backend.t("Firmware value", "قيمة الـ firmware"); value: page.backend.shown(page.d?.firmware_value) }
    InfoRow { label: page.backend.t("Why changes are blocked", "سبب الحجب"); value: page.backend.shown(page.d?.write_block_reason) }
    InfoRow {
        label: page.backend.t("Last change by this tool", "آخر تغيير من الأداة")
        value: page.d?.last_change ? page.backend.profileTitle(page.d.last_change.profile) + " · "
               + page.d.last_change.verification : "—"
    }

    TextEdit { id: clipboard; visible: false }
    PC3.Button {
        Layout.topMargin: Kirigami.Units.largeSpacing
        icon.name: "edit-copy"
        text: page.backend.t("Copy diagnostics", "انسخ التشخيص")
        enabled: page.d !== null
        onClicked: {
            clipboard.text = JSON.stringify(page.d, null, 2)
            clipboard.selectAll()
            clipboard.copy()
            page.backend.report("positive", page.backend.t("Copied. It holds no serial number or user name.",
                                                           "انتسخ. ما فيه رقم تسلسلي ولا اسم مستخدم."))
        }
    }
}

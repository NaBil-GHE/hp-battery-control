import QtQuick
import org.kde.plasma.plasma5support as P5Support

// Every process the GUI starts is here. Arguments are fixed words, listed
// keys or integers; no text from a user or a file reaches a command line.
Item {
    id: backend

    // Root-owned copy; the installer and packages rewrite this path.
    readonly property string helper: "/usr/local/libexec/hp-battery-control"
    readonly property string authorizer: "pkexec"
    // Opens KDE's own confirmation screen; nothing restarts without a second click.
    readonly property string rebootCommand: "qdbus6 org.kde.LogoutPrompt /LogoutPrompt org.kde.LogoutPrompt.promptReboot"
    readonly property string openCommand: "plasmawindowed nabil.ember.battery"

    property var info: null
    property var config: null
    property var past: null
    property var diagnostics: null
    property string statusError: ""
    property string message: ""
    property string messageKind: "info" // info, positive, error
    property bool busy: false
    property bool loadingHistory: false
    property int hours: 24
    property bool active: true

    readonly property bool arabic: {
        const chosen = config ? config.language : "auto"
        return chosen === "ar" || (chosen === "auto" && Qt.locale().name.startsWith("ar"))
    }

    function t(english, arabicText) { return arabic ? arabicText : english }

    function shown(value, unit) {
        return value === null || value === undefined ? "—" : "\u2066" + value + (unit || "") + "\u2069"
    }
    function profileTitle(key) {
        if (key === "health") return t("Maximum battery health", "الحفاظ على البطارية")
        if (key === "automatic") return t("Automatic (HP)", "تلقائي (HP)")
        if (key === "capacity") return t("Maximum capacity", "أقصى سعة")
        return t("Unknown", "غير معروف")
    }
    function statusText(value) {
        const names = { "Charging": t("Charging", "يشحن"), "Discharging": t("Discharging", "يفرّغ"),
                        "Not charging": t("Not charging", "لا يشحن"), "Full": t("Full", "ممتلئة") }
        return names[value] || value || t("Unknown", "غير معروف")
    }
    function adapterText(online) {
        if (online === null || online === undefined) return t("Adapter unknown", "الشاحن غير معروف")
        return online ? t("On AC power", "على الشاحن") : t("On battery", "على البطارية")
    }
    function duration(minutes) {
        if (minutes === null || minutes === undefined) return "—"
        return shown(Math.floor(minutes / 60) + ":" + String(minutes % 60).padStart(2, "0"))
    }

    function run(command) { executable.connectSource(command) }
    function read(arguments) { run(helper + " " + arguments) }

    function refresh() { read("status --json") }
    function loadConfig() { read("config get --json") }
    function loadHistory(range) {
        hours = range
        loadingHistory = true
        read("history --json --points 240 --hours " + Math.floor(range))
    }
    function loadDiagnostics() { read("diagnostics --json") }
    function setConfig(key, value) {
        if (config && config[key] !== value)
            read("config set " + key + " " + value)
    }
    function resetConfig() { read("config reset") }
    function setMonitoring(on) { read("monitoring " + (on ? "on" : "off")) }
    function clearHistory() { read("clear-history") }
    function exportData(format) {
        if (format === "csv" || format === "json")
            run(helper + " export " + format + " > \"$HOME/battery-history-$(date +%Y%m%d-%H%M%S)." + format + "\"")
    }
    function reboot() { run(rebootCommand) }
    function openApp() { run(openCommand) }

    function apply(profile) {
        if (["health", "automatic", "capacity"].indexOf(profile) !== -1)
            change("profile " + profile)
    }
    function restore() { change("restore") }
    function change(action) {
        if (busy) return
        busy = true
        message = ""
        run(authorizer + " " + helper + " " + action)
    }

    function report(kind, text) {
        messageKind = kind
        message = text
    }

    function parse(data) {
        try {
            return JSON.parse(data.stdout)
        } catch (e) {
            return null
        }
    }

    function finishedChange(code, data) {
        busy = false
        const text = String(data.stderr).trim()
        if (code === 0 && /already|nothing to restore/.test(data.stdout))
            report("info", t("Nothing needed to change.", "ما فيه شي يحتاج تغيير."))
        else if (code === 0)
            report("positive", t("Requested. Restart the computer, then check that it is verified.",
                                 "تم الطلب. أعد تشغيل الجهاز ثم تأكد من التحقق."))
        else if (code === 126 || code === 127)
            report("info", t("Nothing changed: not authorized.", "ما تغير شي: لم تكتمل المصادقة."))
        else {
            if (code === 5)
                report("error", t("Another operation is in progress.", "فيه عملية ثانية شغالة."))
            else
                report("error", text || t("The change failed.", "فشل التغيير."))
            read("notify-failure")
        }
        refresh()
    }

    function handle(source, data) {
        const code = data["exit code"]
        if (source === rebootCommand) {
            if (code !== 0) report("error", t("Could not open the restart screen.", "تعذر فتح نافذة إعادة التشغيل."))
            return
        }
        if (source === openCommand) return
        if (source.startsWith(authorizer + " ")) {
            finishedChange(code, data)
            return
        }
        const parsed = parse(data)
        const failed = parsed === null || parsed.error !== undefined
        if (source === helper + " status --json") {
            info = failed ? null : parsed
            statusError = !failed ? "" : parsed ? parsed.error.message
                : t("Cannot read the battery. Run install.sh first.", "تعذرت قراءة البطارية. شغّل install.sh أولاً.")
        } else if (source === helper + " config get --json") {
            if (!failed) config = parsed
        } else if (source.startsWith(helper + " history ")) {
            loadingHistory = false
            past = failed ? null : parsed
            if (failed) report("error", String(data.stderr).trim())
        } else if (source === helper + " diagnostics --json") {
            diagnostics = failed ? null : parsed
        } else {
            if (code !== 0)
                report("error", String(data.stderr).trim())
            else if (source.indexOf(" export ") !== -1)
                report("positive", t("Saved in your home folder.", "انحفظ في مجلدك الرئيسي."))
            if (source.indexOf(" clear-history") !== -1) loadHistory(hours)
            loadConfig()
        }
    }

    P5Support.DataSource {
        id: executable
        engine: "executable"
        onNewData: (source, data) => {
            disconnectSource(source)
            backend.handle(source, data)
        }
    }

    Timer {
        interval: 1000 * Math.max(backend.config ? backend.config.refresh_seconds : 10,
                                  backend.active ? 2 : 30)
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: backend.refresh()
    }

    Component.onCompleted: loadConfig()
}

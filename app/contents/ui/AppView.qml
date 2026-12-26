import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

ColumnLayout {
    id: view
    property var backend
    property alias currentIndex: tabs.currentIndex
    spacing: Kirigami.Units.smallSpacing

    PC3.TabBar {
        id: tabs
        Layout.fillWidth: true
        PC3.TabButton { text: view.backend.t("Overview", "نظرة عامة") }
        PC3.TabButton { text: view.backend.t("Profiles", "الأوضاع") }
        PC3.TabButton { text: view.backend.t("History", "السجل") }
        PC3.TabButton { text: view.backend.t("Diagnostics", "التشخيص") }
        PC3.TabButton { text: view.backend.t("Settings", "الإعدادات") }
        onCurrentIndexChanged: {
            view.backend.message = ""
            if (currentIndex === 2) view.backend.loadHistory(view.backend.hours)
            if (currentIndex === 3) view.backend.loadDiagnostics()
        }
    }

    Kirigami.InlineMessage {
        Layout.fillWidth: true
        visible: view.backend.statusError !== ""
        type: Kirigami.MessageType.Error
        text: view.backend.statusError
    }
    Kirigami.InlineMessage {
        Layout.fillWidth: true
        visible: view.backend.message !== ""
        type: view.backend.messageKind === "error" ? Kirigami.MessageType.Error
            : view.backend.messageKind === "positive" ? Kirigami.MessageType.Positive
            : Kirigami.MessageType.Information
        text: view.backend.message
    }

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: tabs.currentIndex
        OverviewPage { backend: view.backend }
        ProfilesPage { backend: view.backend }
        HistoryPage { backend: view.backend }
        DiagnosticsPage { backend: view.backend }
        SettingsPage { backend: view.backend }
    }
}

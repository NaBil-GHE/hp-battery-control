import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import "."

PlasmoidItem {
    id: root

    // In a panel or the system tray this is a compact widget; otherwise the app.
    readonly property bool inPanel: Plasmoid.formFactor === PlasmaCore.Types.Horizontal
                                    || Plasmoid.formFactor === PlasmaCore.Types.Vertical

    preferredRepresentation: inPanel ? compactRepresentation : fullRepresentation

    Backend {
        id: backend
        active: !root.inPanel || root.expanded
    }

    Plasmoid.icon: "battery"
    toolTipMainText: backend.info ? backend.shown(backend.info.capacity_percent, "%") + " · "
                                    + backend.statusText(backend.info.status)
                                  : backend.t("Battery Control", "التحكم بالبطارية")
    toolTipSubText: backend.info ? backend.profileTitle(backend.info.profile) : backend.statusError

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: backend.t("Open Battery Control", "افتح التحكم بالبطارية")
            icon.name: "window-new"
            onTriggered: backend.openApp()
        },
        PlasmaCore.Action {
            text: backend.t("Refresh", "تحديث")
            icon.name: "view-refresh"
            onTriggered: backend.refresh()
        }
    ]

    compactRepresentation: MouseArea {
        Layout.minimumWidth: indicator.implicitWidth
        Accessible.name: root.toolTipMainText
        Accessible.role: Accessible.Button
        onClicked: root.expanded = !root.expanded
        RowLayout {
            id: indicator
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing
            Kirigami.Icon {
                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                implicitHeight: Kirigami.Units.iconSizes.smallMedium
                source: BatteryIcon.name(backend.info)
            }
            Text {
                visible: root.width > root.height * 1.6
                color: Kirigami.Theme.textColor
                font: Kirigami.Theme.smallFont
                text: backend.info ? backend.shown(backend.info.capacity_percent, "%") : "—"
            }
        }
    }

    fullRepresentation: Item {
        id: page
        Layout.minimumWidth: Kirigami.Units.gridUnit * (root.inPanel ? 18 : 28)
        Layout.minimumHeight: Kirigami.Units.gridUnit * (root.inPanel ? 14 : 30)
        Layout.preferredWidth: Kirigami.Units.gridUnit * (root.inPanel ? 20 : 34)
        Layout.preferredHeight: Kirigami.Units.gridUnit * (root.inPanel ? 14 : 36)
        LayoutMirroring.enabled: backend.arabic
        LayoutMirroring.childrenInherit: true

        Loader {
            id: loader
            anchors { fill: parent; margins: Kirigami.Units.largeSpacing }
            sourceComponent: root.inPanel ? panel : app
        }
        Component { id: app; AppView { backend: backendRef() } }
        Component { id: panel; PanelView { backend: backendRef() } }
    }

    function backendRef() { return backend }
}

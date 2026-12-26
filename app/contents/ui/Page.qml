import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3

// A vertically scrolling column.
PC3.ScrollView {
    id: view
    default property alias content: column.data
    contentWidth: availableWidth
    PC3.ScrollBar.horizontal.policy: PC3.ScrollBar.AlwaysOff

    ColumnLayout {
        id: column
        width: view.availableWidth
        spacing: Kirigami.Units.smallSpacing
    }
}

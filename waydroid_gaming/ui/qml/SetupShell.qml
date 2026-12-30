import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    color: theme.bgBase
    LayoutMirroring.enabled: bridge.isRtl
    LayoutMirroring.childrenInherit: true

    Theme { id: theme }

    WaydroidInstallerDialog {
        anchors.fill: parent
        anchors.margins: 16
        theme: theme
        allowTranslatorOnly: !!bridge.status.containerInitialized
        onDone: bridge.closeSetupModal()
    }
}

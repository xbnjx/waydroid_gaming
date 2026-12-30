import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    required property var theme
    required property string activeDrawer

    signal toggleDrawer(string drawerId)
    signal pickApk()
    signal openArm()

    width: 64
    color: theme.bgSurface
    border.color: theme.borderSubtle
    border.width: 1

    component AbbrButton: Button {
        property string abbr: ""
        property bool active: false
        property color accentColor: theme.accentBlue

        Layout.fillWidth: true
        Layout.preferredHeight: 52
        hoverEnabled: true

        background: Rectangle {
            radius: theme.radiusSm
            color: parent.active
                   ? theme.bgCardHover
                   : (parent.hovered ? theme.bgCard : "transparent")
            border.width: parent.active ? 1 : 0
            border.color: parent.accentColor
        }

        contentItem: Label {
            text: parent.abbr
            color: parent.active ? parent.accentColor : theme.textPrimary
            font.pixelSize: 13
            font.bold: true
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 6
        spacing: 8

        AbbrButton {
            abbr: "KM"
            active: root.activeDrawer === "keymapper" || bridge.keymapperActive
            accentColor: theme.accentGreen
            ToolTip.visible: hovered
            ToolTip.text: bridge.tr["keymapper.title"] || "Keymapper"
            onClicked: root.toggleDrawer("keymapper")
        }

        AbbrButton {
            abbr: "APK"
            ToolTip.visible: hovered
            ToolTip.text: bridge.tr["btn.install_apk"] || "Install APK"
            onClicked: root.pickApk()
        }

        AbbrButton {
            abbr: "RES"
            active: root.activeDrawer === "resolution"
            ToolTip.visible: hovered
            ToolTip.text: bridge.tr["resolution.title"] || "16:9 Resolution"
            onClicked: root.toggleDrawer("resolution")
        }

        AbbrButton {
            abbr: "ARM"
            accentColor: theme.accentAmber
            ToolTip.visible: hovered
            ToolTip.text: bridge.tr["settings.translator"] || "ARM Translator"
            onClicked: root.openArm()
        }

        Item { Layout.fillHeight: true }

        AbbrButton {
            abbr: bridge.currentLanguage.toUpperCase()
            active: root.activeDrawer === "lang"
            ToolTip.visible: hovered
            ToolTip.text: bridge.tr["settings.language"] || "Language"
            onClicked: root.toggleDrawer("lang")
        }
    }
}

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: theme.bgBase
    LayoutMirroring.enabled: bridge.isRtl
    LayoutMirroring.childrenInherit: true

    Theme { id: theme }

    property string selectedTranslator: bridge.status.activeTranslator || "libhoudini"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 14

        Label {
            text: bridge.tr["settings.translator"] || "ARM Translator"
            color: theme.textPrimary
            font.pixelSize: 17
            font.bold: true
        }

        Label {
            text: (bridge.tr["settings.translator"] || "Active") + ": "
                  + (bridge.status.activeTranslator || "none").toUpperCase()
            color: theme.accentGreen
            font.pixelSize: 12
            font.bold: true
        }

        ComboBox {
            id: armCombo
            Layout.fillWidth: true
            textRole: "label"
            valueRole: "id"
            model: [
                { id: "libhoudini", label: bridge.tr["installer.arm_libhoudini"] || "libhoudini (Best compatibility)" },
                { id: "libndk", label: bridge.tr["installer.arm_libndk"] || "libndk (Developed by Google, may have bugs)" },
                { id: "none", label: bridge.tr["installer.arm_none"] || "Native x86 / x86_64 (No ARM translator)" }
            ]
            Component.onCompleted: syncIndex()
            Connections {
                target: bridge
                function onStatusChanged() { armCombo.syncIndex() }
            }
            function syncIndex() {
                var active = bridge.status.activeTranslator || "libhoudini"
                for (var i = 0; i < model.length; ++i) {
                    if (model[i].id === active) {
                        currentIndex = i
                        root.selectedTranslator = active
                        break
                    }
                }
            }
            onActivated: function(idx) {
                if (idx >= 0 && idx < model.length) {
                    root.selectedTranslator = model[idx].id
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            height: 40
            radius: theme.radiusSm
            color: theme.bgCard
            border.color: theme.borderSubtle

            RowLayout {
                anchors.fill: parent
                anchors.margins: 8
                Label {
                    text: (bridge.tr["installer.bundle_status"] || "Local Installer Bundle") + ":"
                    color: theme.textSecondary
                    font.pixelSize: 12
                }
                Label {
                    property string key: root.selectedTranslator + ":13"
                    property bool ready: root.selectedTranslator === "none"
                                         || !!(bridge.status.bundledTranslators && bridge.status.bundledTranslators[key])
                    text: ready
                          ? (bridge.tr["installer.bundle_ready"] || "Local archive ready")
                          : (bridge.tr["installer.bundle_missing"] || "Local archive missing")
                    color: ready ? theme.accentGreen : theme.accentAmber
                    font.pixelSize: 12
                    font.bold: true
                }
                Item { Layout.fillWidth: true }
                BusyIndicator {
                    running: bridge.installerBusy
                    visible: bridge.installerBusy
                    Layout.preferredWidth: 20
                    Layout.preferredHeight: 20
                }
            }
        }

        Button {
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            enabled: !bridge.installerBusy
            text: bridge.tr["btn.switch_translator"] || "Apply ARM Translator"
            onClicked: armConfirmDialog.open()
            background: Rectangle {
                radius: theme.radiusSm
                color: parent.enabled ? theme.accentBlue : theme.bgCard
            }
            contentItem: Label {
                text: parent.text
                color: "#081018"
                font.bold: true
                font.pixelSize: 13
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            TextArea {
                readOnly: true
                text: bridge.installerLog
                placeholderText: bridge.tr["installer.log"] || "Installer Output"
                color: theme.textPrimary
                font.family: "monospace"
                font.pixelSize: 11
                wrapMode: TextArea.Wrap
                onTextChanged: cursorPosition = length
                background: Rectangle {
                    color: theme.bgSurface
                    radius: theme.radiusSm
                    border.color: theme.borderSubtle
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }
            Button {
                text: bridge.tr["btn.close"] || "Close"
                onClicked: bridge.closeSetupModal()
            }
        }
    }

    Dialog {
        id: armConfirmDialog
        modal: true
        anchors.centerIn: parent
        width: Math.min(420, root.width - 32)
        title: bridge.tr["confirm.arm_title"] || "Restart Emulator & Container?"

        background: Rectangle {
            color: theme.bgSurface
            radius: theme.radiusMd
            border.color: theme.borderSubtle
        }

        contentItem: ColumnLayout {
            spacing: 14
            Label {
                text: (bridge.tr["confirm.arm_msg"] || "Switching ARM translator to '{arm}' requires restarting the Android container and emulator. Restart now?")
                      .replace("{arm}", root.selectedTranslator)
                color: theme.textSecondary
                font.pixelSize: 13
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Button {
                    Layout.fillWidth: true
                    text: bridge.tr["btn.cancel"] || "Cancel"
                    onClicked: armConfirmDialog.close()
                }
                Button {
                    Layout.fillWidth: true
                    text: bridge.tr["confirm.restart_apply"] || "Restart & Apply"
                    onClicked: {
                        armConfirmDialog.close()
                        bridge.switchTranslator(root.selectedTranslator, "13")
                    }
                    background: Rectangle {
                        radius: theme.radiusSm
                        color: theme.accentBlue
                    }
                    contentItem: Label {
                        text: parent.text
                        color: "#081018"
                        font.bold: true
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }
    }
}

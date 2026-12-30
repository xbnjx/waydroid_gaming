import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: theme.bgBase
    LayoutMirroring.enabled: bridge.isRtl
    LayoutMirroring.childrenInherit: true

    property string activeDrawer: "" // "" | "keymapper" | "resolution" | "lang"
    onActiveDrawerChanged: bridge.setDrawerOpen(activeDrawer !== "")

    Theme { id: theme }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // Expandable drawer panel when RES / LANG / KM is open
        Rectangle {
            visible: root.activeDrawer !== ""
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: theme.bgSurface
            border.color: theme.borderSubtle
            border.width: 1

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    Label {
                        text: root.activeDrawer === "resolution"
                              ? (bridge.tr["resolution.title"] || "16:9 Resolution")
                              : (root.activeDrawer === "lang"
                                 ? (bridge.tr["settings.language"] || "Language")
                                 : (bridge.tr["keymapper.title"] || "Keymapper (scrcpy-server)"))
                        color: theme.textPrimary
                        font.pixelSize: 15
                        font.bold: true
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Button {
                        text: "X"
                        onClicked: root.activeDrawer = ""
                    }
                }

                // 16:9 Resolution picker
                ColumnLayout {
                    visible: root.activeDrawer === "resolution"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 8

                    Label {
                        text: (bridge.tr["resolution.monitor_info"] || "Monitor: {w}x{h}")
                              .replace("{w}", String(bridge.status.monitorWidth || 1920))
                              .replace("{h}", String(bridge.status.monitorHeight || 1080))
                        color: theme.accentBlue
                        font.pixelSize: 12
                        font.bold: true
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: bridge.resolutionPresets

                        delegate: Rectangle {
                            required property var modelData
                            property bool selected: bridge.settings.width === modelData.width
                                                    && bridge.settings.height === modelData.height
                            width: ListView.view.width
                            height: modelData.exceedsMonitor ? 64 : 48
                            radius: theme.radiusSm
                            color: selected ? theme.bgCardHover : theme.bgCard
                            border.color: selected
                                          ? theme.accentGreen
                                          : (modelData.exceedsMonitor ? theme.accentAmber : theme.borderSubtle)
                            border.width: selected ? 2 : 1

                            MouseArea {
                                anchors.fill: parent
                                onClicked: bridge.applyResolution(modelData.width, modelData.height)
                            }

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 2

                                RowLayout {
                                    Layout.fillWidth: true
                                    Label {
                                        text: modelData.label
                                        color: theme.textPrimary
                                        font.bold: selected
                                        font.pixelSize: 12
                                        Layout.fillWidth: true
                                    }
                                    Label {
                                        visible: !!modelData.isDefault
                                        text: bridge.tr["resolution.default_tag"] || "Default"
                                        color: theme.accentGreen
                                        font.pixelSize: 10
                                        font.bold: true
                                    }
                                }

                                Label {
                                    visible: !!modelData.exceedsMonitor
                                    text: (bridge.tr["resolution.exceeds_monitor"] || "Larger than monitor ({w}x{h}): works, renders extra pixels")
                                          .replace("{w}", String(bridge.status.monitorWidth || 1920))
                                          .replace("{h}", String(bridge.status.monitorHeight || 1080))
                                    color: theme.accentAmber
                                    font.pixelSize: 10
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                            }
                        }
                    }
                }

                // 16-Language picker
                ListView {
                    visible: root.activeDrawer === "lang"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 6
                    model: bridge.languages

                    delegate: Rectangle {
                        required property var modelData
                        property bool selected: bridge.currentLanguage === modelData.code
                        width: ListView.view.width
                        height: 38
                        radius: theme.radiusSm
                        color: selected ? theme.bgCardHover : theme.bgCard
                        border.color: selected ? theme.accentGreen : theme.borderSubtle

                        MouseArea {
                            anchors.fill: parent
                            onClicked: bridge.setLanguage(modelData.code)
                        }

                        Label {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            text: modelData.name + " (" + modelData.code + ")"
                            color: theme.textPrimary
                            font.bold: selected
                            font.pixelSize: 12
                        }
                    }
                }

                // Keymapper controls
                ColumnLayout {
                    visible: root.activeDrawer === "keymapper"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 8

                    Button {
                        Layout.fillWidth: true
                        text: bridge.keymapperActive
                              ? (bridge.tr["keymapper.active"] || "Keymapper Active")
                              : (bridge.tr["btn.toggle_keymapper"] || "Toggle Keymapper")
                        onClicked: bridge.toggleKeymapper()
                        background: Rectangle {
                            radius: theme.radiusSm
                            color: bridge.keymapperActive ? theme.accentGreen : theme.bgCard
                            border.color: theme.accentGreen
                        }
                        contentItem: Label {
                            text: parent.text
                            color: bridge.keymapperActive ? "#081018" : theme.textPrimary
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        Button { Layout.fillWidth: true; text: "+ Tap"; onClicked: bridge.addBinding("tap", 0.72, 0.65) }
                        Button { Layout.fillWidth: true; text: "+ WASD"; onClicked: bridge.addBinding("wasd", 0.20, 0.72) }
                        Button { Layout.fillWidth: true; text: "+ Aim"; onClicked: bridge.addBinding("aim", 0.62, 0.45) }
                    }

                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: bridge.activeProfile.bindings || []

                        delegate: Rectangle {
                            required property var modelData
                            width: ListView.view.width
                            height: 40
                            radius: theme.radiusSm
                            color: theme.bgCard
                            border.color: theme.borderSubtle

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 8
                                Label {
                                    text: modelData.kind.toUpperCase() + "  (" + modelData.key + ")"
                                    color: theme.textPrimary
                                    font.pixelSize: 12
                                    Layout.fillWidth: true
                                }
                                Button {
                                    text: "X"
                                    onClicked: bridge.removeBinding(modelData.id)
                                }
                            }
                        }
                    }

                    Button {
                        Layout.fillWidth: true
                        text: bridge.tr["btn.save_profile"] || "Save Keymap"
                        onClicked: bridge.saveKeymap()
                    }
                }
            }
        }

        // Right-edge abbreviation rail
        ToolSidebar {
            Layout.fillHeight: true
            theme: theme
            activeDrawer: root.activeDrawer
            onToggleDrawer: function(drawerId) {
                root.activeDrawer = (root.activeDrawer === drawerId) ? "" : drawerId
            }
            onPickApk: bridge.openApkPicker()
            onOpenArm: bridge.openArmModal()
        }
    }
}

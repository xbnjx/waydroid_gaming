import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ApplicationWindow {
    id: appWin
    visible: true
    width: bridge.status.containerInitialized ? 1360 : 740
    height: bridge.status.containerInitialized ? 760 : 600
    minimumWidth: bridge.status.containerInitialized ? 960 : 500
    minimumHeight: bridge.status.containerInitialized ? 540 : 460
    title: bridge.tr["app.title"] || "Waydroid Gaming"
    color: theme.bgBase

    LayoutMirroring.enabled: bridge.isRtl
    LayoutMirroring.childrenInherit: true

    property string activeDrawer: "" // "" | "keymapper" | "resolution" | "lang"
    onActiveDrawerChanged: {
        bridge.setEmbeddedVisible(
            !!bridge.status.containerInitialized
            && activeDrawer === ""
            && !closeConfirmDialog.opened
            && !installerModal.opened
        )
    }
    property string toastText: ""
    property bool toastOk: true
    property bool allowDirectExit: false
    property bool wasInitialized: !!bridge.status.containerInitialized

    Theme { id: theme }

    Component.onCompleted: {
        if (bridge.status.containerInitialized && !bridge.status.sessionRunning) {
            bridge.startWindowedSession("")
        }
    }

    onClosing: function(close) {
        if (allowDirectExit || !bridge.status.containerInitialized) {
            close.accepted = true
            return
        }
        close.accepted = false
        closeConfirmDialog.open()
    }

    Connections {
        target: bridge
        function onToastMessage(msg, ok) {
            appWin.toastText = msg
            appWin.toastOk = ok
            toastTimer.restart()
        }
        function onStatusChanged() {
            var nowInit = !!bridge.status.containerInitialized
            if (!appWin.wasInitialized && nowInit) {
                appWin.wasInitialized = true
                bridge.startWindowedSession("")
            }
        }
    }

    Timer {
        id: toastTimer
        interval: 4000
        onTriggered: appWin.toastText = ""
    }

    FileDialog {
        id: apkPicker
        title: bridge.tr["btn.install_apk"] || "Install APK"
        nameFilters: ["Android APK (*.apk)", "All files (*)"]
        onAccepted: bridge.installApk(selectedFile.toString())
    }

    // Close confirmation dialog ("Close emulator including Android container?")
    Dialog {
        id: closeConfirmDialog
        modal: true
        anchors.centerIn: parent
        width: 470
        title: bridge.tr["close.title"] || "Close Waydroid Gaming?"
        onOpenedChanged: bridge.setEmbeddedVisible(
            !!bridge.status.containerInitialized && appWin.activeDrawer === "" && !opened && !installerModal.opened
        )

        background: Rectangle {
            color: theme.bgSurface
            radius: theme.radiusLg
            border.color: theme.borderSubtle
        }

        contentItem: ColumnLayout {
            spacing: 16

            Label {
                text: bridge.tr["close.message"] || "Do you want to close the emulator including the Android container?"
                color: theme.textSecondary
                font.pixelSize: 13
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 8

                Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    text: bridge.tr["close.with_container"] || "Close Emulator & Stop Container"
                    onClicked: {
                        bridge.closeEmulator(true)
                        appWin.allowDirectExit = true
                        appWin.close()
                    }
                    background: Rectangle {
                        radius: theme.radiusSm
                        color: theme.accentRed
                    }
                    contentItem: Label {
                        text: parent.text
                        color: "#FFFFFF"
                        font.bold: true
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }

                Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38
                    text: bridge.tr["close.window_only"] || "Close Window Only"
                    onClicked: {
                        bridge.closeEmulator(false)
                        appWin.allowDirectExit = true
                        appWin.close()
                    }
                }

                Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34
                    text: bridge.tr["btn.cancel"] || "Cancel"
                    onClicked: closeConfirmDialog.close()
                }
            }
        }
    }

    // ARM Translator switcher modal (accessible anytime via ARM button)
    Dialog {
        id: installerModal
        modal: true
        anchors.centerIn: parent
        width: 680
        height: 560
        padding: 0
        onOpenedChanged: bridge.setEmbeddedVisible(
            !!bridge.status.containerInitialized && appWin.activeDrawer === "" && !closeConfirmDialog.opened && !opened
        )
        background: Item {}
        contentItem: WaydroidInstallerDialog {
            theme: theme
            allowTranslatorOnly: true
            onDone: installerModal.close()
        }
    }

    // =========================================================================
    // MODE 1: NO ANDROID CONTAINER -> ONLY INSTALLER SETUP VIEW
    // =========================================================================
    Item {
        anchors.fill: parent
        anchors.margins: 20
        visible: !bridge.status.containerInitialized

        WaydroidInstallerDialog {
            anchors.fill: parent
            theme: theme
            allowTranslatorOnly: false
        }
    }

    // =========================================================================
    // MODE 2: BLUESTACKS-STYLE EMULATOR WINDOW + RIGHT EDGE ABBR TOOLBAR
    // =========================================================================
    RowLayout {
        anchors.fill: parent
        spacing: 0
        visible: !!bridge.status.containerInitialized
        onVisibleChanged: {
            if (visible && !bridge.status.sessionRunning) {
                bridge.startWindowedSession("")
            }
            bridge.setEmbeddedVisible(
                visible
                && appWin.activeDrawer === ""
                && !closeConfirmDialog.opened
                && !installerModal.opened
            )
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            AndroidLiveView {
                anchors.fill: parent
                anchors.margins: 10
                theme: theme
                hostWindow: appWin
                showKeymapEditor: appWin.activeDrawer === "keymapper"
            }

            // Slide-out drawer for RES (16:9) or LANG (16 languages)
            Rectangle {
                visible: appWin.activeDrawer === "resolution" || appWin.activeDrawer === "lang"
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.right: parent.right
                anchors.margins: 10
                width: 350
                radius: theme.radiusLg
                color: theme.bgSurface
                border.color: theme.borderSubtle
                border.width: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 12

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            text: appWin.activeDrawer === "resolution"
                                  ? (bridge.tr["resolution.title"] || "16:9 Resolution")
                                  : (bridge.tr["settings.language"] || "Language")
                            color: theme.textPrimary
                            font.pixelSize: 16
                            font.bold: true
                            Layout.fillWidth: true
                        }
                        Button {
                            text: "X"
                            onClicked: appWin.activeDrawer = ""
                        }
                    }

                    // 16:9 Resolution picker
                    ColumnLayout {
                        visible: appWin.activeDrawer === "resolution"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 10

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
                            spacing: 8
                            model: bridge.resolutionPresets

                            delegate: Rectangle {
                                required property var modelData
                                property bool selected: bridge.settings.width === modelData.width
                                                        && bridge.settings.height === modelData.height
                                width: ListView.view.width
                                height: modelData.exceedsMonitor ? 66 : 50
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
                                    anchors.margins: 10
                                    spacing: 2

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Label {
                                            text: modelData.label
                                            color: theme.textPrimary
                                            font.bold: selected
                                            font.pixelSize: 13
                                            Layout.fillWidth: true
                                        }
                                        Label {
                                            visible: !!modelData.isDefault
                                            text: bridge.tr["resolution.default_tag"] || "Default"
                                            color: theme.accentGreen
                                            font.pixelSize: 11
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
                        visible: appWin.activeDrawer === "lang"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: bridge.languages

                        delegate: Rectangle {
                            required property var modelData
                            property bool selected: bridge.currentLanguage === modelData.code
                            width: ListView.view.width
                            height: 40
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
                                anchors.leftMargin: 12
                                text: modelData.name + " (" + modelData.code + ")"
                                color: theme.textPrimary
                                font.bold: selected
                                font.pixelSize: 13
                            }
                        }
                    }
                }
            }

            // Toast notification banner
            Rectangle {
                visible: appWin.toastText.length > 0
                anchors.bottom: parent.bottom
                anchors.left: parent.left
                anchors.margins: 18
                width: Math.min(440, toastLabel.implicitWidth + 32)
                height: toastLabel.implicitHeight + 18
                radius: theme.radiusSm
                color: appWin.toastOk ? "#123524" : "#3B181E"
                border.color: appWin.toastOk ? theme.accentGreen : theme.accentRed
                border.width: 1

                Label {
                    id: toastLabel
                    anchors.centerIn: parent
                    width: parent.width - 24
                    text: appWin.toastText
                    color: theme.textPrimary
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }
        }

        // Right-edge BlueStacks-style toolbar with abbreviations
        ToolSidebar {
            Layout.fillHeight: true
            theme: theme
            activeDrawer: appWin.activeDrawer
            onToggleDrawer: function(drawerId) {
                appWin.activeDrawer = (appWin.activeDrawer === drawerId) ? "" : drawerId
            }
            onPickApk: apkPicker.open()
            onOpenArm: installerModal.open()
        }
    }
}

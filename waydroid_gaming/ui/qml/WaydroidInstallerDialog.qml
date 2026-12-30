import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    required property var theme
    property bool allowTranslatorOnly: !!bridge.status.containerInitialized
    signal done()

    color: theme.bgSurface
    radius: theme.radiusLg
    border.color: theme.borderSubtle
    border.width: 1

    property string selectedSystemType: bridge.status.systemType || "GAPPS"
    readonly property string selectedAndroidVersion: "13"
    property string selectedTranslator: bridge.status.containerInitialized
                                        ? (bridge.status.activeTranslator || "libhoudini")
                                        : "libhoudini"

    ScrollView {
        anchors.fill: parent
        anchors.margins: 18
        clip: true
        contentWidth: availableWidth

        ColumnLayout {
            width: parent.width
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Image {
                    source: "../assets/waydroid-gaming.png"
                    Layout.preferredWidth: 38
                    Layout.preferredHeight: 38
                    fillMode: Image.PreserveAspectFit
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Label {
                        text: bridge.tr["installer.title"] || "Waydroid Container & ARM Translator Setup"
                        color: theme.textPrimary
                        font.pixelSize: 17
                        font.bold: true
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                    Label {
                        text: bridge.tr["installer.subtitle"] || "All packages & ARM translators are bundled offline. Only Android container images are downloaded on init."
                        color: theme.textSecondary
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }

                ComboBox {
                    Layout.preferredWidth: 150
                    textRole: "name"
                    valueRole: "code"
                    model: bridge.languages
                    Component.onCompleted: {
                        for (var i = 0; i < bridge.languages.length; ++i) {
                            if (bridge.languages[i].code === bridge.currentLanguage) {
                                currentIndex = i
                                break
                            }
                        }
                    }
                    onActivated: bridge.setLanguage(currentValue)
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: theme.borderSubtle
            }

            GridLayout {
                columns: root.width >= 560 ? 2 : 1
                columnSpacing: 14
                rowSpacing: 10
                Layout.fillWidth: true

                Label {
                    text: bridge.tr["installer.system_type"] || "Android Image Type"
                    color: theme.textSecondary
                    font.pixelSize: 13
                    Layout.fillWidth: root.width < 560
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Repeater {
                        model: [
                            { id: "GAPPS", title: "GAPPS (Google Play)" },
                            { id: "VANILLA", title: "VANILLA (Clean AOSP)" }
                        ]
                        delegate: Button {
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredHeight: 38
                            text: modelData.title
                            onClicked: root.selectedSystemType = modelData.id
                            background: Rectangle {
                                radius: theme.radiusSm
                                color: root.selectedSystemType === modelData.id ? theme.bgCardHover : theme.bgCard
                                border.color: root.selectedSystemType === modelData.id ? theme.accentBlue : theme.borderSubtle
                                border.width: root.selectedSystemType === modelData.id ? 2 : 1
                            }
                            contentItem: Label {
                                text: parent.text
                                color: root.selectedSystemType === modelData.id ? theme.textPrimary : theme.textSecondary
                                font.bold: root.selectedSystemType === modelData.id
                                font.pixelSize: 12
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }
                }

                Label {
                    text: bridge.tr["installer.android_version"] || "Android Version"
                    color: theme.textSecondary
                    font.pixelSize: 13
                    Layout.fillWidth: root.width < 560
                }
                Rectangle {
                    Layout.fillWidth: true
                    height: 36
                    radius: theme.radiusSm
                    color: theme.bgCard
                    border.color: theme.borderSubtle
                    Label {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 12
                        text: "Android 13 (x86_64)"
                        color: theme.textPrimary
                        font.pixelSize: 13
                        font.bold: true
                    }
                }

                Label {
                    text: bridge.tr["installer.translator"] || "ARM Translation Layer"
                    color: theme.textSecondary
                    font.pixelSize: 13
                    Layout.fillWidth: root.width < 560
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
                    Component.onCompleted: syncArmIndex()
                    Connections {
                        target: bridge
                        function onStatusChanged() { armCombo.syncArmIndex() }
                    }
                    function syncArmIndex() {
                        for (var i = 0; i < model.length; ++i) {
                            if (model[i].id === root.selectedTranslator) {
                                currentIndex = i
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
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: bundleRow.implicitHeight + 16
                radius: theme.radiusSm
                color: theme.bgCard
                border.color: theme.borderSubtle

                RowLayout {
                    id: bundleRow
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 8
                    Label {
                        text: (bridge.tr["installer.bundle_status"] || "Local Installer Bundle") + ":"
                        color: theme.textSecondary
                        font.pixelSize: 12
                    }
                    Label {
                        property string key: root.selectedTranslator + ":" + root.selectedAndroidVersion
                        property bool ready: root.selectedTranslator === "none"
                                             || !!(bridge.status.bundledTranslators && bridge.status.bundledTranslators[key])
                        text: ready
                              ? (bridge.tr["installer.bundle_ready"] || "Local archive ready")
                              : (bridge.tr["installer.bundle_missing"] || "Local archive missing")
                        color: ready ? theme.accentGreen : theme.accentAmber
                        font.pixelSize: 12
                        font.bold: true
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                    BusyIndicator {
                        running: bridge.installerBusy
                        visible: bridge.installerBusy
                        Layout.preferredWidth: 20
                        Layout.preferredHeight: 20
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    enabled: !bridge.installerBusy
                    text: bridge.tr["btn.install_container"] || "Install / Initialize Container"
                    onClicked: bridge.installContainer(
                        root.selectedSystemType,
                        root.selectedAndroidVersion,
                        root.selectedTranslator
                    )
                    background: Rectangle {
                        radius: theme.radiusSm
                        color: parent.enabled ? theme.accentGreen : theme.bgCard
                    }
                    contentItem: Label {
                        text: parent.text
                        color: "#081018"
                        font.bold: true
                        font.pixelSize: 13
                        elide: Text.ElideRight
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }

                Button {
                    visible: root.allowTranslatorOnly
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
                        elide: Text.ElideRight
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }

            Dialog {
                id: armConfirmDialog
                modal: true
                anchors.centerIn: parent
                width: Math.min(430, root.width - 32)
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
                                bridge.switchTranslator(
                                    root.selectedTranslator,
                                    root.selectedAndroidVersion
                                )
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

            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(130, root.height - 390)
                clip: true

                TextArea {
                    id: logArea
                    readOnly: true
                    text: bridge.installerLog
                    placeholderText: bridge.tr["installer.log"] || "Installer Output"
                    color: theme.textPrimary
                    font.family: "monospace"
                    font.pixelSize: 11
                    wrapMode: TextArea.Wrap
                    onTextChanged: cursorPosition = length
                    background: Rectangle {
                        color: theme.bgBase
                        radius: theme.radiusSm
                        border.color: theme.borderSubtle
                    }
                }
            }

            RowLayout {
                visible: root.allowTranslatorOnly
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Button {
                    text: bridge.tr["btn.close"] || "Close"
                    onClicked: root.done()
                }
            }
        }
    }
}

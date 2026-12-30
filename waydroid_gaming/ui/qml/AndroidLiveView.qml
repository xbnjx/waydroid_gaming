import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property var theme
    required property var hostWindow
    required property bool showKeymapEditor

    property point lastMousePos: Qt.point(0, 0)
    property bool hasLastMouse: false
    property var waylandCompositorObj: null

    ListModel { id: waylandSurfaces }

    Component.onCompleted: {
        // Prefer weston/cage nested compositor when available; avoids GNOME Mutter EGL_WL_bind_wayland_display limitation
        bridge.set_qt_compositor_available(false)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        // Keymapper editing bar (visible when KM button is active)
        Rectangle {
            visible: root.showKeymapEditor
            Layout.fillWidth: true
            height: 46
            radius: theme.radiusSm
            color: theme.bgCard
            border.color: theme.accentGreen
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 8

                Label {
                    text: bridge.tr["keymapper.title"] || "Keymapper (scrcpy-server)"
                    color: theme.textPrimary
                    font.pixelSize: 13
                    font.bold: true
                }

                Item { Layout.fillWidth: true }

                Button {
                    text: bridge.tr["btn.add_tap"] || "+ Tap Key"
                    onClicked: bridge.addBinding("tap", 0.72, 0.65)
                }

                Button {
                    text: bridge.tr["btn.add_wasd"] || "+ WASD Pad"
                    onClicked: bridge.addBinding("wasd", 0.20, 0.72)
                }

                Button {
                    text: bridge.tr["btn.add_aim"] || "+ Mouse Aim"
                    onClicked: bridge.addBinding("aim", 0.62, 0.45)
                }

                Button {
                    text: bridge.tr["btn.save_profile"] || "Save Keymap"
                    onClicked: bridge.saveKeymap()
                }

                Button {
                    text: bridge.keymapperActive
                          ? (bridge.tr["keymapper.active"] || "Keymapper Active")
                          : (bridge.tr["btn.toggle_keymapper"] || "Toggle Keymapper")
                    onClicked: {
                        bridge.toggleKeymapper()
                        viewportFocus.forceActiveFocus()
                    }
                    background: Rectangle {
                        radius: theme.radiusSm
                        color: bridge.keymapperActive ? theme.accentGreen : theme.bgSurface
                        border.color: theme.accentGreen
                    }
                    contentItem: Label {
                        text: parent.text
                        color: bridge.keymapperActive ? "#081018" : theme.textPrimary
                        font.bold: true
                        font.pixelSize: 12
                        leftPadding: 10
                        rightPadding: 10
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }

        // Centered 16:9 Android Emulator Viewport
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                id: viewportContainer
                property real targetAspect: (bridge.settings.width || 1680) / Math.max(1, bridge.settings.height || 720)
                width: Math.min(parent.width, parent.height * targetAspect)
                height: width / targetAspect
                anchors.centerIn: parent
                radius: theme.radiusMd
                color: "#05080F"
                border.color: bridge.keymapperActive ? theme.accentGreen : theme.borderSubtle
                border.width: 2
                clip: true

                function syncNativeViewport() {
                    if (!root.visible || !visible || width <= 0 || height <= 0) return
                    var pt = viewportContainer.mapToItem(null, 2, 2)
                    bridge.syncViewportGeometry(
                        Math.round(pt.x),
                        Math.round(pt.y),
                        Math.round(viewportContainer.width - 4),
                        Math.round(viewportContainer.height - 4)
                    )
                }
                onXChanged: syncNativeViewport()
                onYChanged: syncNativeViewport()
                onWidthChanged: syncNativeViewport()
                onHeightChanged: syncNativeViewport()
                onVisibleChanged: syncNativeViewport()

                // Live Wayland surfaces rendered inside this window
                Repeater {
                    model: waylandSurfaces
                    delegate: Loader {
                        anchors.fill: parent
                        sourceComponent: Component {
                            Item {
                                anchors.fill: parent
                                Component.onCompleted: {
                                    var item = Qt.createQmlObject(
                                        'import QtQuick; import QtWayland.Compositor; ShellSurfaceItem { anchors.fill: parent }',
                                        this,
                                        "shellSurfaceItem"
                                    )
                                    item.shellSurface = model.shellSurface
                                }
                            }
                        }
                    }
                }

                Item {
                    id: viewportFocus
                    anchors.fill: parent
                    focus: true

                    Keys.onPressed: function(event) {
                        if (bridge.keymapperActive && !event.isAutoRepeat) {
                            var k = event.text ? event.text : Qt.keyToString(event.key)
                            if (event.key === Qt.Key_Space) k = "Space"
                            else if (event.key === Qt.Key_Tab) k = "Tab"
                            if (bridge.forwardKeyPress(k)) {
                                event.accepted = true
                            }
                        }
                    }

                    Keys.onReleased: function(event) {
                        if (bridge.keymapperActive && !event.isAutoRepeat) {
                            var k = event.text ? event.text : Qt.keyToString(event.key)
                            if (event.key === Qt.Key_Space) k = "Space"
                            else if (event.key === Qt.Key_Tab) k = "Tab"
                            if (bridge.forwardKeyRelease(k)) {
                                event.accepted = true
                            }
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        propagateComposedEvents: !bridge.keymapperActive
                        onPressed: function(mouse) {
                            viewportFocus.forceActiveFocus()
                            root.lastMousePos = Qt.point(mouse.x, mouse.y)
                            root.hasLastMouse = true
                            if (bridge.keymapperActive && mouse.button === Qt.LeftButton) {
                                bridge.forwardKeyPress("MouseLeft")
                            } else {
                                mouse.accepted = false
                            }
                        }
                        onReleased: function(mouse) {
                            if (bridge.keymapperActive && mouse.button === Qt.LeftButton) {
                                bridge.forwardKeyRelease("MouseLeft")
                            } else {
                                mouse.accepted = false
                            }
                        }
                        onPositionChanged: function(mouse) {
                            if (bridge.keymapperActive && root.hasLastMouse) {
                                var dx = mouse.x - root.lastMousePos.x
                                var dy = mouse.y - root.lastMousePos.y
                                root.lastMousePos = Qt.point(mouse.x, mouse.y)
                                bridge.forwardMouseDelta(dx, dy)
                            }
                        }
                    }

                    ColumnLayout {
                        visible: waylandSurfaces.count === 0
                        anchors.centerIn: parent
                        spacing: 10
                        width: Math.min(parent.width * 0.72, 540)

                        Label {
                            Layout.alignment: Qt.AlignHCenter
                            text: bridge.status.sessionRunning
                                  ? (bridge.tr["status.session_running"] || "Window session active")
                                  : "Booting Android container in window..."
                            color: bridge.status.sessionRunning ? theme.accentGreen : theme.textSecondary
                            font.pixelSize: 16
                            font.bold: true
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        Label {
                            Layout.alignment: Qt.AlignHCenter
                            text: (bridge.settings.width || 1280) + "x" + (bridge.settings.height || 720)
                                  + " (16:9)  •  ARM: " + (bridge.status.activeTranslator || "none").toUpperCase()
                                  + "  •  Render: " + (bridge.status.renderBackend || "multi_windows")
                            color: theme.accentBlue
                            font.pixelSize: 12
                            horizontalAlignment: Text.AlignHCenter
                        }
                    }

                    // Keymapper visual overlay chips
                    Repeater {
                        model: (root.showKeymapEditor || bridge.keymapperActive)
                               ? (bridge.activeProfile.bindings || [])
                               : []

                        delegate: Rectangle {
                            id: bindingChip
                            required property var modelData
                            property int chipSize: modelData.kind === "wasd" ? 90 : 42

                            width: chipSize
                            height: chipSize
                            radius: chipSize / 2
                            x: Math.max(0, Math.min(viewportContainer.width - width, modelData.x * viewportContainer.width - width / 2))
                            y: Math.max(0, Math.min(viewportContainer.height - height, modelData.y * viewportContainer.height - height / 2))
                            color: modelData.kind === "wasd"
                                   ? Qt.rgba(0.22, 0.74, 0.97, 0.25)
                                   : (modelData.kind === "aim"
                                      ? Qt.rgba(0.96, 0.62, 0.04, 0.30)
                                      : Qt.rgba(0.18, 0.84, 0.45, 0.30))
                            border.color: modelData.kind === "wasd"
                                          ? theme.accentBlue
                                          : (modelData.kind === "aim" ? theme.accentAmber : theme.accentGreen)
                            border.width: 2

                            Label {
                                anchors.centerIn: parent
                                text: modelData.kind === "wasd"
                                      ? "W\nA   D\nS"
                                      : (modelData.key || modelData.label)
                                color: theme.textPrimary
                                font.pixelSize: modelData.kind === "wasd" ? 11 : 12
                                font.bold: true
                                horizontalAlignment: Text.AlignHCenter
                            }

                            MouseArea {
                                anchors.fill: parent
                                enabled: root.showKeymapEditor
                                drag.target: bindingChip
                                drag.minimumX: 0
                                drag.minimumY: 0
                                drag.maximumX: viewportContainer.width - bindingChip.width
                                drag.maximumY: viewportContainer.height - bindingChip.height
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onClicked: function(mouse) {
                                    if (mouse.button === Qt.RightButton) {
                                        bridge.removeBinding(modelData.id)
                                    }
                                }
                                onReleased: {
                                    var nx = (bindingChip.x + bindingChip.width / 2) / Math.max(1, viewportContainer.width)
                                    var ny = (bindingChip.y + bindingChip.height / 2) / Math.max(1, viewportContainer.height)
                                    bridge.moveBinding(modelData.id, nx, ny)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

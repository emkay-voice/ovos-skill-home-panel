// One page of the house's buttons on ovos-shell (Qt). home_<n>.qml each show this with their own part of the
// skill's data (p0 … p15), so the shell swipes between the pages as between any skill's pages.
// The same page for ovos-gui-web is gui/web/home_<n>.json; both draw what panel.py builds.
import QtQuick 2.12
import QtQuick.Layouts 1.4
import QtQuick.Controls 2.12
import Mycroft 1.0 as Mycroft

Mycroft.Delegate {
    id: root
    property string part: "p0"
    readonly property var page: sessionData[part] || ({})
    readonly property string skill: "ovos-skill-home-panel.emkay-voice"
    skillBackgroundColor: "#05070a"
    leftPadding: 0
    rightPadding: 0
    topPadding: 0
    bottomPadding: 0

    function send(event, data) {
        triggerGuiEvent(skill + "." + event, data)
    }

    Flickable {
        anchors.fill: parent
        anchors.margins: 24
        contentHeight: column.implicitHeight
        clip: true

        ColumnLayout {
            id: column
            width: parent.width
            spacing: 16

            // every page's name, the current one lit: tapped to go there
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Repeater {
                    model: page.tabs || []
                    delegate: Rectangle {
                        width: tabText.implicitWidth + 28
                        height: 40
                        radius: 20
                        color: modelData.current ? "#22a7f0" : "#141b24"
                        border.color: "#2c3846"
                        Label {
                            id: tabText
                            anchors.centerIn: parent
                            text: modelData.name
                            color: "white"
                            font.pixelSize: 18
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.send("go", {"index": modelData.index})
                        }
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                text: page.title || ""
                color: "white"
                font.pixelSize: 34
                font.bold: true
                elide: Text.ElideRight
            }

            Label {
                Layout.fillWidth: true
                visible: !!page.note
                text: page.note || ""
                color: "#c7d0dc"
                font.pixelSize: 20
                wrapMode: Text.WordWrap
            }

            // who is home ("Right now"): lit when home
            Flow {
                Layout.fillWidth: true
                visible: (page.people || []).length > 0
                spacing: 12
                Repeater {
                    model: page.people || []
                    delegate: Rectangle {
                        width: Math.max(120, personName.implicitWidth + 28)
                        height: 64
                        radius: 14
                        color: modelData.home ? "#22a7f0" : "#141b24"
                        border.color: "#2c3846"
                        Column {
                            anchors.centerIn: parent
                            Label {
                                id: personName
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.name
                                color: "white"
                                font.pixelSize: 20
                                font.bold: true
                            }
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.text
                                color: modelData.home ? "white" : "#c7d0dc"
                                font.pixelSize: 14
                            }
                        }
                    }
                }
            }

            // what plays on the speakers and screens: pause, stop, the volume
            GridLayout {
                Layout.fillWidth: true
                visible: (page.players || []).length > 0
                columns: Math.max(2, Math.floor(column.width / 220))
                columnSpacing: 12
                rowSpacing: 12
                Repeater {
                    model: page.players || []
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 128
                        radius: 16
                        color: modelData.on ? "#22a7f0" : "#141b24"
                        border.color: "#2c3846"
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 2
                            // Home Assistant's icon for it (a data: SVG); the emoji where the screen can't draw that
                            Image {
                                id: playerPic
                                Layout.alignment: Qt.AlignHCenter
                                Layout.preferredWidth: 40
                                Layout.preferredHeight: 40
                                sourceSize.width: 40
                                sourceSize.height: 40
                                source: modelData.image || ""
                                visible: status === Image.Ready
                            }
                            Label {
                                Layout.alignment: Qt.AlignHCenter
                                visible: playerPic.status !== Image.Ready
                                text: modelData.icon
                                font.pixelSize: 32
                            }
                            Label {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: modelData.name
                                color: "white"
                                font.pixelSize: 20
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            Label {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: modelData.state || ""
                                color: modelData.on ? "white" : "#c7d0dc"
                                font.pixelSize: 16
                                elide: Text.ElideRight
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.send("play", {"id": modelData.id, "do": modelData["do"]})
                        }
                    }
                }
            }

            // meters: a temperature, a car's charge – the reading, a bar from min to max, the name
            Flow {
                Layout.fillWidth: true
                visible: (page.gauges || []).length > 0
                spacing: 12
                Repeater {
                    model: page.gauges || []
                    delegate: Rectangle {
                        width: 200
                        height: 118
                        radius: 14
                        color: "#141b24"
                        border.color: "#2c3846"
                        Column {
                            anchors.centerIn: parent
                            spacing: 6
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.text
                                color: "white"
                                font.pixelSize: 28
                                font.bold: true
                            }
                            Rectangle {
                                width: 160
                                height: 10
                                radius: 5
                                color: "#2c3846"
                                Rectangle {
                                    height: parent.height
                                    radius: 5
                                    color: "#22a7f0"
                                    width: parent.width * Math.max(0, Math.min(1, (modelData.value - modelData.min)
                                                                               / Math.max(1, modelData.max - modelData.min)))
                                }
                            }
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.name
                                color: "#c7d0dc"
                                font.pixelSize: 15
                            }
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                visible: !!modelData.sub
                                text: modelData.sub || ""
                                color: "#8a96a6"
                                font.pixelSize: 13
                            }
                        }
                    }
                }
            }

            // what is tapped: lit when on
            GridLayout {
                Layout.fillWidth: true
                visible: (page.tiles || []).length > 0
                columns: Math.max(2, Math.floor(column.width / 220))
                columnSpacing: 12
                rowSpacing: 12
                Repeater {
                    model: page.tiles || []
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 128
                        radius: 16
                        color: modelData.on ? "#22a7f0" : "#141b24"
                        border.color: "#2c3846"
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: 10
                            spacing: 2
                            // Home Assistant's icon for it (a data: SVG); the emoji where the screen can't draw that
                            Image {
                                id: pic
                                Layout.alignment: Qt.AlignHCenter
                                Layout.preferredWidth: 40
                                Layout.preferredHeight: 40
                                sourceSize.width: 40
                                sourceSize.height: 40
                                source: modelData.image || ""
                                visible: status === Image.Ready
                            }
                            Label {
                                Layout.alignment: Qt.AlignHCenter
                                visible: pic.status !== Image.Ready
                                text: modelData.icon
                                font.pixelSize: 32
                            }
                            Label {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: modelData.name
                                color: "white"
                                font.pixelSize: 20
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            Label {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: modelData.state || ""
                                color: modelData.on ? "white" : "#c7d0dc"
                                font.pixelSize: 16
                                elide: Text.ElideRight
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.send("tap", {"id": modelData.id})
                        }
                    }
                }
            }

            // − and + for the heat
            Flow {
                Layout.fillWidth: true
                visible: (page.heat || []).length > 0
                spacing: 12
                Repeater {
                    model: page.heat || []
                    delegate: Rectangle {
                        width: 180
                        height: 96
                        radius: 16
                        color: "#141b24"
                        border.color: "#2c3846"
                        Column {
                            anchors.centerIn: parent
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.name
                                color: "#c7d0dc"
                                font.pixelSize: 14
                            }
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.symbol + "  " + modelData.target
                                color: "white"
                                font.pixelSize: 28
                                font.bold: true
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.send("heat", {"id": modelData.id, "step": modelData.step})
                        }
                    }
                }
            }

            // what is only read
            Flow {
                Layout.fillWidth: true
                visible: (page.readings || []).length > 0
                spacing: 12
                Repeater {
                    model: page.readings || []
                    delegate: Rectangle {
                        width: Math.max(140, readingName.implicitWidth + 24)
                        height: 80
                        radius: 14
                        color: "#141b24"
                        border.color: "#2c3846"
                        Column {
                            anchors.centerIn: parent
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.value
                                color: "white"
                                font.pixelSize: 24
                                font.bold: true
                            }
                            Label {
                                id: readingName
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.name
                                color: "#c7d0dc"
                                font.pixelSize: 14
                            }
                        }
                    }
                }
            }

            // "More": every room and page, tapped to open it in the first place
            GridLayout {
                Layout.fillWidth: true
                visible: (page.places || []).length > 0
                columns: Math.max(2, Math.floor(column.width / 220))
                columnSpacing: 12
                rowSpacing: 12
                Repeater {
                    model: page.places || []
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 88
                        radius: 16
                        color: modelData.on ? "#1478c8" : "#141b24"
                        border.color: "#2c3846"
                        Column {
                            anchors.centerIn: parent
                            spacing: 4
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.name
                                color: "white"
                                font.pixelSize: 22
                            }
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                visible: !!modelData.sub
                                text: modelData.sub || ""
                                color: "#c7d0dc"
                                font.pixelSize: 16
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.send("view", {"page": modelData.id})
                        }
                    }
                }
            }

            // "which room am I in?"
            GridLayout {
                Layout.fillWidth: true
                visible: (page.rooms || []).length > 0
                columns: Math.max(2, Math.floor(column.width / 220))
                columnSpacing: 12
                rowSpacing: 12
                Repeater {
                    model: page.rooms || []
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 80
                        radius: 16
                        color: "#141b24"
                        border.color: "#2c3846"
                        Label {
                            anchors.centerIn: parent
                            text: modelData.name
                            color: "white"
                            font.pixelSize: 22
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.send("here", {"room": modelData.id})
                        }
                    }
                }
            }

            Button {
                visible: !!page.all_off
                text: page.all_off || ""
                onClicked: root.send("all_off", {})
            }
        }
    }
}

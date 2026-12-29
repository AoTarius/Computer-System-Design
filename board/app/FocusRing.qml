import QtQuick 2.12

Rectangle {
    property bool selected: false
    anchors.fill: parent
    anchors.margins: -6
    radius: parent.radius + 6
    color: "transparent"
    border.color: "#ffe36a"
    border.width: 5
    visible: selected
    z: 2
}

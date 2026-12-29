import QtQuick 2.12
import QtQuick.Window 2.12

Window {
    id: win
    visible: true
    visibility: Window.FullScreen
    width: 720; height: 1280
    color: "#0a121e"
    property var snapshot: ({})
    property bool busy: false
    property bool shown: false
    property bool received: false
    property int failures: 0
    property string phase: failures > 10 ? "offline" : (snapshot.phase || "settle")
    property var top: snapshot.top || []
    property bool accepted: win.top.length > 0 && win.top[0][1] >= .4
    property color mint: "#63e6c4"
    property color soft: "#a1b7cc"
    property color accent: phase === "returning" ? "#ffb568" : phase === "writing" ? mint : phase === "waiting" ? "#85caff" : soft
    property string url: "http://127.0.0.1:18768/"
    function update() {
        if (busy) return
        busy = true
        var req = new XMLHttpRequest()
        req.onreadystatechange = function() {
            if (req.readyState !== XMLHttpRequest.DONE) return
            busy = false
            if (req.status !== 200) { failures++; return }
            snapshot = JSON.parse(req.responseText)
            failures = 0
            if (!received && snapshot.phase) {
                received = true
                console.log("Connected", snapshot.phase)
            }
            curve.requestPaint()
        }
        req.open("GET",url+"state")
        req.send()
    }
    function command(name) {
        var req = new XMLHttpRequest()
        req.open("POST",url+name)
        req.setRequestHeader("X-AirWrite","1")
        req.send("")
    }
    Timer { interval: 80; running: true; repeat: true; onTriggered: win.update() }
    onFrameSwapped: if (!shown) { shown=true;console.log("Frame",width,height) }

    Item {
        width:720; height:1280; anchors.centerIn:parent
        scale: Math.min(win.width/720,win.height/1280)
        Text { x:36;y:35;text:win.snapshot.digits?"AirWrite":"AirCalc";color:"white";font.pixelSize:44;font.bold:true }
        Rectangle {
            x:290;y:28;width:246;height:68;radius:18;color:"#203249"
            Text { anchors.centerIn:parent;text:win.snapshot.digits?"切换至计算器":"切换至数字识别";color:mint;font.pixelSize:25 }
            MouseArea { anchors.fill:parent;onClicked:win.command("switch") }
        }
        CalcPanel {
            x:0;y:123;visible: !win.snapshot.digits
            s:win.snapshot;phase:win.phase
            onAction:win.command(cmd)
        }
        Rectangle {
            x:558;y:28;width:128;height:68;radius:18;color:"#203249"
            Text { anchors.centerIn:parent;text:"退出  ×";color:"white";font.pixelSize:26 }
            MouseArea { anchors.fill:parent;onClicked:Qt.quit() }
        }
        Item {
            anchors.fill:parent;visible:!!win.snapshot.digits
        Rectangle {
            x:34;y:126;width:652;height:156;radius:26
            color:phase==="writing"?"#103831":phase==="returning"?"#392b20":"#152639"
            Rectangle { x:24;y:36;width:16;height:16;radius:8;color:accent }
            Text {
                x:56;y:17;color:accent;font.pixelSize:39;font.bold:true
                text: phase==="waiting"?"等待书写":phase==="writing"?(win.snapshot.closing?"确认停顿":"正在书写"):phase==="returning"?"自由复位":phase==="paused"?"已暂停":phase==="offline"?"连接中断":"准备中"
            }
            Text {
                x:25;y:87;color:"#dbe6ef";font.pixelSize:27
                text: win.snapshot.note || (phase==="waiting"?"直接写下一个数字，写完稍停":phase==="writing"?"收笔后稍停，等橙色亮起再移动":phase==="returning"?(win.snapshot.moved?"到达起点后稍停":"移到下一笔起点，或原地稍等"):phase==="paused"?"点击继续即可重新开始":"请自然握持开发板")
            }
        }
        Text { x:40;y:316;text:"当前数字";font.pixelSize:26;color:soft }
        Text { x:350;y:316;width:330;horizontalAlignment:Text.AlignRight;text:"RK3568   /   NPU";color:mint;font.pixelSize:25 }
        Text {
            x:30;y:350;width:660;height:286;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
            text:accepted?win.top[0][0]:(win.top.length?"?":"–");font.pixelSize:260;font.bold:true;color:accepted?"#f6fbff":"#425872"
        }
        Text {
            x:34;y:638;width:652;horizontalAlignment:Text.AlignHCenter;font.pixelSize:26;color:soft
            text:win.top.length?"得分  "+(100*win.top[0][1]).toFixed(1)+"%      推理  "+win.snapshot.ms.toFixed(2)+" ms":"V2   ·   加速度增强"
        }
        Rectangle {
            x:34;y:704;width:652;height:150;radius:22;color:"#142338"
            Text { x:24;y:17;text:"最近输入";color:soft;font.pixelSize:24 }
            Text { x:24;y:57;width:604;height:72;verticalAlignment:Text.AlignVCenter
                text:win.snapshot.history||"—";font.pixelSize:54;font.bold:true;font.letterSpacing:7;color:mint
                fontSizeMode:Text.Fit;minimumPixelSize:32 }
        }
        Text { x:40;y:890;text:"运动强度";color:soft;font.pixelSize:24 }
        Text { x:421;y:890;text:"●  书写";color:mint;font.pixelSize:23 }
        Text { x:563;y:890;text:"●  复位";color:"#ffb568";font.pixelSize:23 }
        }
        Canvas {
            id:curve;x:36;y:win.snapshot.digits?944:750;width:648;height:win.snapshot.digits?142:132
            onPaint:{
                var c=getContext("2d"), a=win.snapshot.trace||[]
                c.fillStyle="#101e2d";c.fillRect(0,0,width,height)
                for(var i=0;i<a.length;i++){
                    var p=a[i][1]
                    if(p==="writing"||p==="returning"){
                        c.fillStyle=p==="writing"?"#19483f":"#513925"
                        c.fillRect(width-(a.length-i)*10,0,10,height)
                    }
                }
                c.beginPath();c.strokeStyle="#deedf6";c.lineWidth=3
                for(var j=0;j<a.length;j++){
                    var x=width-(a.length-j)*10,y=height-9-Math.min(1,Math.log(1+a[j][0])/3)*(height-18)
                    if(j===0)c.moveTo(x,y);else c.lineTo(x,y)
                }
                c.stroke()
            }
        }
        Row {
            visible:!!win.snapshot.digits;x:34;y:1126;spacing:14
            Repeater {
                model:["back","clear","pause"]
                Rectangle {
                    width:208;height:104;radius:21;color:index===2?mint:"#203249"
                    Text { anchors.centerIn:parent;font.pixelSize:32;font.bold:true;color:index===2?"#0c2524":"white"
                        text:index===0?"退格":index===1?"清空":phase==="paused"?"继续":"暂停" }
                    MouseArea { anchors.fill:parent;onClicked:win.command(modelData) }
                }
            }
        }
        Text {
            x:28;y:1238;width:664;height:36;horizontalAlignment:Text.AlignHCenter
            color:win.snapshot.key?mint:soft;font.pixelSize:21
            text:win.snapshot.key||"V+  开始 / 暂停      V−  退格      长按 V+  更多"
        }
        Rectangle {
            anchors.fill:parent;color:"#e60a121e"
            visible:!!win.snapshot.menu && win.snapshot.menu.length>0
            MouseArea { anchors.fill:parent }
            Text{x:42;y:92;text:"按键菜单";color:"white";font.pixelSize:48;font.bold:true}
            Text{x:44;y:186;text:"V−  下一项     V+  确认     ESC  返回";color:mint;font.pixelSize:28}
            Text{x:44;y:246;text:"长按 V− 可向前选择";color:soft;font.pixelSize:24}
            Grid {
                x:36;y:330;columns:2;spacing:16
                Repeater {
                    model:win.snapshot.menu||[]
                    Rectangle {
                        width:316;height:119;radius:18
                        property bool current:win.snapshot.focus===index
                        color:current?mint:"#203249"
                        Text{
                            width:parent.width-12;height:parent.height;anchors.centerIn:parent
                            horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
                            font.pixelSize:31;font.bold:true;fontSizeMode:Text.Fit;minimumPixelSize:22
                            text:modelData;color:parent.current?"#0c2524":"white"
                        }
                    }
                }
            }
        }
    }
}

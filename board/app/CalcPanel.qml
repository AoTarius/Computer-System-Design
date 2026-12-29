import QtQuick 2.12

Item {
    id: panel
    width:720;height:1150
    property var s: ({})
    property string phase: s.phase || "settle"
    property var guesses: s.top || []
    property color mint: "#63e6c4"
    property color soft: "#a1b7cc"
    property bool timed: s.mode==="single"||s.mode==="timed"
    property bool done: !!s.result
    property string choice: s.chosen>=0 && guesses[s.chosen]?guesses[s.chosen][0]:""
    signal action(string cmd)
    function title(){
        if(phase==="offline")return "连接中断"
        if(phase==="paused")return done?"计算完成":s.note?"请确认":"已暂停"
        if(phase==="returning")return "自由复位"
        if(phase==="waiting")return "等待书写"
        if(phase==="writing")return s.closing?"确认停顿":"正在书写"
        return "准备中"
    }
    function hint(){
        if(s.note)return s.note
        if(phase==="returning")return s.moved?"到达起点后稍停":"移到下一笔起点，或原地稍等"
        if(timed)return (phase==="ready"?"倒计时  ":"剩余  ")+Number(s.remaining||0).toFixed(1)+" 秒"
        if(phase==="paused")return done?"退格返回算式，或重新开始":"点下方输入方式继续"
        if(phase==="writing")return "写完稍停，橙色时复位"
        return "写数字或运算符，画 ~ 计算"
    }
    Rectangle {
        x:34;y:0;width:652;height:195;radius:24;color:"#142338"
        Text{x:24;y:16;color:soft;font.pixelSize:23;text:"RK3568  /  NPU"}
        Text{x:330;y:16;width:296;horizontalAlignment:Text.AlignRight;color:soft;font.pixelSize:23;text:"~  表示等于"}
        Flickable {
            x:24;y:53;width:604;height:40;clip:true;contentWidth:formula.width;contentHeight:height
            onContentWidthChanged:contentX=Math.max(contentWidth-width,0)
            Text{id:formula;color:soft;font.pixelSize:28;text:done?s.expr+" =":s.expr?"当前算式":"等待输入"}
        }
        Flickable {
            x:24;y:89;width:604;height:96;clip:true;contentWidth:answer.width;contentHeight:height
            onContentWidthChanged:contentX=Math.max(contentWidth-width,0)
            Text{id:answer;color:mint;height:96;verticalAlignment:Text.AlignVCenter
                text:s.result||s.expr||"0";font.bold:true;font.pixelSize:text.length>11?46:76}
        }
    }
    Rectangle {
        x:34;y:212;width:652;height:165;radius:22
        color:phase==="writing"?"#103831":phase==="returning"?"#392b20":"#152639"
        Text{x:24;y:18;color:phase==="returning"?"#ffb568":phase==="waiting"?"#85caff":mint
            text:panel.title();font.pixelSize:38;font.bold:true}
        Text{x:24;y:83;width:470;height:54;verticalAlignment:Text.AlignVCenter;color:"#e3ecf8"
            text:panel.hint();font.pixelSize:26;fontSizeMode:Text.Fit;minimumPixelSize:19}
        Text{x:500;y:0;width:130;height:156;horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
            color:"white";text:choice==="~"?"=":choice||"·";font.pixelSize:85;font.bold:true}
        Rectangle {
            x:24;y:144;width:604;height:6;radius:3;color:"#304257";visible:timed
            Rectangle{height:6;radius:3;color:mint;width:parent.width*Math.max(0,1-(s.remaining||0)/(phase==="ready"?2:2.5))}
        }
    }
    Text{x:38;y:397;text:"候选结果";font.pixelSize:26;color:"white"}
    Text{x:264;y:399;width:412;horizontalAlignment:Text.AlignRight;font.pixelSize:23;color:soft
        text:guesses.length?"推理  "+Number(s.ms).toFixed(2)+" ms":"V2  ·  加速度增强"}
    Row {
        x:34;y:448;spacing:14
        Repeater {
            model:3
            Rectangle{
                width:208;height:107;radius:18
                FocusRing { selected: s.button==="pick/"+s.revision+"/"+index }
                property var pair:panel.guesses[index]
                color:s.chosen===index?"#103831":"#142338"
                border.width:2;border.color:s.chosen===index?mint:"#283e54"
                Text{x:15;y:0;width:68;height:107;verticalAlignment:Text.AlignVCenter;horizontalAlignment:Text.AlignHCenter
                    text:parent.pair?parent.pair[0]:"–";font.pixelSize:48;font.bold:true;color:s.chosen===index?mint:"white"}
                Text{x:89;y:0;width:111;height:107;verticalAlignment:Text.AlignVCenter;text:parent.pair?(parent.pair[1]*100).toFixed(1)+"%":"—";font.pixelSize:24;color:soft}
                MouseArea{anchors.fill:parent;enabled:!!parent.pair;onClicked:panel.action("pick/"+s.revision+"/"+index)}
            }
        }
    }
    Text{x:38;y:580;text:"运动强度";color:soft;font.pixelSize:24}
    Text{x:415;y:580;text:"●  书写";color:mint;font.pixelSize:23}
    Text{x:555;y:580;text:"●  复位";color:"#ffb568";font.pixelSize:23}
    Text{x:38;y:777;width:644;height:64;text:done?"计算完成后暂停。点自动输入开始新算式。":"点候选可改选并暂停，画 ~ 或点等号计算。"
        font.pixelSize:25;verticalAlignment:Text.AlignVCenter;color:soft;fontSizeMode:Text.Fit;minimumPixelSize:20}
    Row{
        x:34;y:862;spacing:14
        Repeater {
            model:["single","timed","auto"]
            Rectangle {
                FocusRing { selected: s.button===modelData }
                width:208;height:102;radius:20
                property bool active: s.mode===modelData
                color:active?"#ffbb7a":index===2?mint:"#203249"
                Text{anchors.centerIn:parent;font.pixelSize:29;font.bold:true;color:parent.active||index===2?"#0c2231":"white"
                    text:parent.active?["取消单笔","停止连续","停止自动"][index]:["输入一笔","连续输入","自动输入"][index]}
                MouseArea{anchors.fill:parent;onClicked:panel.action(modelData)}
            }
        }
    }
    Row{
        x:34;y:984;spacing:14
        Repeater {
            model:["back","clear","equals"]
            Rectangle{
                FocusRing { selected: s.button===modelData }
                width:208;height:96;radius:20;color:"#203249"
                Text{anchors.centerIn:parent;font.pixelSize:index===2?43:29;color:index===2?mint:"white";text:["退格","清空","="][index]}
                MouseArea{anchors.fill:parent;onClicked:panel.action(modelData)}
            }
        }
    }
}

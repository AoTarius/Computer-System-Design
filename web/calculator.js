// Integer input, exact rational arithmetic until display. No expression evaluation via eval.
function compute(text) {
  if (!/^[0-9]+(?:[+−×/][0-9]+)*$/.test(text)) throw Error('请先补全算式。')
  const parts=text.split(/([+−×/])/)
  let sum=0n,den=1n,num=BigInt(parts[0]),div=1n
  for(let i=1;i<parts.length;i+=2){
    const op=parts[i],n=BigInt(parts[i+1])
    if(op==='×') num*=n
    else if(op==='/'){
      if(n===0n) throw Error('除数不能为零，请退格修改。')
      div*=n
    }else{
      sum=sum*div+num*den
      den*=div
      num=op==='−'?-n:n
      div=1n
    }
  }
  sum=sum*div+num*den
  den*=div
  const sign=sum<0n?'−':''
  if(sum<0n)sum=-sum
  const scale=10n**10n
  const scaled=(sum*scale+den/2n)/den
  const tail=String(scaled%scale).padStart(10,'0').replace(/0+$/,'')
  return {value:(scaled?sign:'')+String(scaled/scale)+(tail?'.'+tail:''),approx:sum*scale%den!==0n}
}
class AirCalc {
  constructor(){ this.clear() }
  clear(){this.text='';this.result=null}
  back(){
    if(this.result)this.result=null
    else this.text=this.text.slice(0,-1)
  }
  input(symbol){
    if(symbol==='~'){
      this.result=compute(this.text)
      return
    }
    if(!/^[0-9+−×/]$/.test(symbol))throw Error('未知手势，请重试。')
    if(this.result){
      if(/[0-9]/.test(symbol)) this.clear()
      else throw Error('请先清空，或退格返回原算式。')
    }
    if(!/[0-9]/.test(symbol)&&!/[0-9]$/.test(this.text))throw Error('这里需要数字，请重新输入。')
    if(this.text.length>=64)throw Error('算式已满，请退格或清空。')
    this.text+=symbol
  }
}
if(typeof module!=='undefined')module.exports={AirCalc,compute}

import { games, modes, themes, pad, isMulti, type Query, type Result, type Theme } from './model'

export async function makePoster(query: Query, result: Result, theme: Theme) {
  const canvas = document.createElement('canvas')
  const mascot = new Image()
  mascot.src = '/lucky.svg'
  await mascot.decode()
  const ctx = canvas.getContext('2d')!
  const [,accent,bg] = themes[theme]
  const rows = result.tickets.map(t => ({
    multi:isMulti(t), nums:[...t.front,...t.back], split:t.front.length
  }))
  const height = 556 + rows.reduce((v,r)=>v+Math.ceil(r.nums.length/9)*82+56,0)
  canvas.width = 900
  canvas.height = height
  function rect(x:number,y:number,w:number,h:number,r:number,color:string){
    ctx.fillStyle=color
    ctx.beginPath()
    ctx.roundRect(x,y,w,h,r)
    ctx.fill()
  }
  function label(s:string,x:number,y:number,size:number,color=accent,weight=600){
    ctx.font=weight+' '+size+'px "Microsoft YaHei",sans-serif'
    ctx.fillStyle=color
    ctx.fillText(s,x,y)
  }
  rect(0,0,900,height,0,bg)
  rect(38,202,824,height-255,32,'white')
  label('七颗日签',68,99,56)
  label(query.date+'   /   '+games[query.lottery].title+' · '+modes[query.algorithm].title,70,154,26)
  ctx.drawImage(mascot,492,22,370,152)
  let y=263
  rows.forEach((row,i)=>{
    label(pad(i+1)+'    '+(row.multi?'复式  '+row.split+' + '+(row.nums.length-row.split)+'   ·   '+result.units+' 注':'单式'),80,y,24)
    row.nums.forEach((n,j)=>{
      const x=119+(j%9)*82, cy=y+54+Math.floor(j/9)*82
      rect(x-32,cy-32,64,64,32,j<row.split?'#eb4f41':'#347be1')
      ctx.textAlign='center'
      label(pad(n),x,cy+11,30,'white',700)
      ctx.textAlign='left'
    })
    y+=Math.ceil(row.nums.length/9)*82+56
  })
  rect(78,y-15,744,2,1,bg)
  label('合计 '+result.bets+' 注   ·   '+result.amount+' 元',80,y+34,29)
  label(result.fortune.title+'    /    幸运数字 '+pad(result.fortune.number),80,y+98,30)
  label(result.fortune.text,80,y+143,25,'#495953',400)
  label('仅供娱乐，选号方式不会提高中奖概率。',80,y+205,21,'#687971',400)
  return canvas.toDataURL('image/png')
}

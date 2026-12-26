# 七颗日签

一个免登录的趣味选号网站。第二版支持大乐透、双色球的单式、复式和混合生成。所有算法仅用于娱乐，不提供投注或预测服务。

## 本地启动

Windows 上双击 `start.cmd`，看到 Uvicorn 启动成功后在浏览器打开 [七颗日签](http://127.0.0.1:8765)。按 Ctrl+C 停止。如果已经有服务运行，直接访问该地址即可。

首次从源码运行建议使用 Python 3.12 以上版本和 Node.js 22.12 以上版本。脚本在缺少依赖或构建产物时会联网安装。前端改动后执行 `npm.cmd run build`，刷新页面即可。修改 Python 代码后需重启服务。

手动安装与运行命令如下，适用于 Windows PowerShell。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd ci
npm.cmd run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

macOS 和 Linux 下将 `.\.venv\Scripts\python.exe` 换成 `.venv/bin/python`，将 `npm.cmd` 换成 `npm`。本地单进程版由 FastAPI 直接提供 `dist` 中的静态页面，无需数据库。

开发时在一个终端运行 `.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000`，另一个终端运行 `npm.cmd run dev`。使用 Vite 给出的地址，前端会将 /api 请求转发至 8000 端口。

## 使用

- 选择「复式」可以修改两区球数和组数。想让每次号码都随机，选择「随缘机选」。点「随机规格」可随机切换到一种常用的小复式。切换时若球数不合法，界面会同时调整另一区。
- 选择「单式 + 复式」可指定 1 至 10 注单式和 1 至 5 组复式。同一批复式使用相同规格。图钉固定整行，换批时只重抽其他行。也可以点「固定单式」逐行输入，例如大乐透的 `01 03 08 16 22 + 02 09`。未填满的单式会自动补齐。
- 想保留现有整批单式时点「固定并加复式」。此操作清除手动锁球。固定单式不随锁号、日期和算法改变，切换彩种、退出混合模式或刷新页面将取消固定。长期保留请点爱心收藏。
- 单式按每注 2 元计算，复式按两区组合数的乘积折算，不计追加或倍投。例如大乐透 6+3 为 6×3=18 注，另加 3 注单式合计 21 注、42 元。每组复式上限为 10000 注。参见[体彩规则](https://static.sporttery.cn/res_1_0/cmsv2/upload/docfile/202601/1511220935li.pdf)和[福彩规则](https://www.sxfc.gov.cn/upload/resources/file/2026/01/16/526598.pdf)。
- 幸运日历可查看每一天的幸运数字和签文，选中日期后可用这一天选号。顶部调色板可切换暖阳绿、樱花粉、海盐蓝三种主题。票面右上角可导出当前整批号码的 PNG 海报，海报在本机生成，不含输入的昵称、心愿和生日字段。
- 点击横幅内日期可以切换到纪念日，日期范围为 1900 至 2100 年。默认值按北京时间取当天日期。
- 今日运势可以保留月日。例如 12 月 26 日，前区或红球会包含 26，后区或蓝球会包含 12。关闭开关可解除日期锁定。
- 生日密码和心愿选号需输入相应内容。再次点选当前玩法可编辑。个人输入在请求中交给本机 Python 服务处理，服务不保存这些内容，收藏仅包含日期、彩种和号码。
- 五行八卦结合日柱、五行与农历年月日之和映射出的卦象。映射规则为本站趣味设计。
- 点击球可以锁定该区的号码。锁定号码会保留在下一批新生成的每行号码池中。复式展开时部分组合可能不含该号码。切换彩种时清空锁号。批内校验包括复式之间以及复式和单式之间的重复组合。锁号多、号码池重叠严重时，有限次数内可能找不到满足条件的组合，页面会保留原结果并提示调整。
- 月相模式使用农历日序与传统月相名。星座幸运根据所选星座与日期选号。缘分选号用两个昵称，顺序不影响结果。混沌选号取 Logistic 映射迭代 64 次的值参与生成随机种子。
- 换一组时可以回看最多 30 组结果。更改玩法、日期、注数或保留月日开关后从第 1 组重新开始。收藏只存在当前浏览器的当前站点下，清除站点数据会丢失收藏。

## API 与实现

启动后查看 [交互式 API 文档](http://127.0.0.1:8765/docs)。接口为 `POST /api/v1/generate`。

```json
{
  "lottery": "dlt",
  "algorithm": "daily",
  "date": "2026-12-26",
  "keep_date": true,
  "round": 1,
  "front": [8],
  "back": [],
  "plan": {
    "singles": 3,
    "multiples": 1,
    "sizes": [6, 3],
    "fixed": [{"front": [1, 3, 8, 16, 22], "back": [2, 9]}]
  }
}
```

- `lottery` 支持 `dlt` 和 `ssq`。两个区的锁定号码分别放入 `front` 和 `back`，同区禁重。
- `algorithm` 支持 `daily`、`birthday`、`elements`、`wish`、`random`、`moon`、`zodiac`、`pair`、`chaos`。生日模式另传 `birthday`，心愿模式另传最长 80 字的 `wish`，星座模式传 `zodiac`（如金牛座），缘分模式传 `names`（两个昵称组成的数组）。日期统一用 YYYY-MM-DD。
- `plan.singles` 包含已固定的单式数量，`plan.multiples` 是复式组数，任一为零可以只生成另一类。`sizes` 是每组复式的两区球数，单式模式可传该彩种基础规格。未传 `plan` 时兼容第一版 `count` 参数。
- 返回 `tickets`（固定单式、其他单式、复式）、`date`、`fortune`、`calendar`、每组复式注数 `units`、实际总注数 `bets` 和基本金额 `amount`。`combinations` 是最后一次抽样前的候选池大小。参数不合法或无法生成不重复的组合返回 HTTP 422。
- `GET /api/v1/calendar?year=2026&month=12` 按日返回整月签文。
- `backend/draw.py` 用 lunar_python 生成历法信息。除随缘机选使用系统随机源外，各玩法通过 SHA-256 生成种子，使用独立的 Python 随机数生成器。在所有可用组合的序号中无放回抽样，再按字典序还原前后区，避免反复试抽。每日签文单独按日期生成，与彩种及选号结果无关。
- `src/` 包含 Vue、TypeScript、Tailwind CSS 和 GSAP 前端，插画在 `public/` 中。页面无需外部图片、字体或第三方 API。

## 验证

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run build
npm.cmd run test:e2e
```

端到端测试默认在 Windows 使用 Edge，通过模拟剪贴板检查复制内容。没有 Edge 时可执行 `npx.cmd playwright install chromium` 并设置 `$env:BROWSER_CHANNEL = "chromium"`。测试将复用本机 8765 端口的服务或自行启动服务。

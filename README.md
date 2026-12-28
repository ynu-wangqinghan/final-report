# final-report
1.安装

```bash
cd risk _assistant
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

依赖只有三个：streamlit、pandas、openai。

配置（可选）

密钥只从环境变量读取，仓库里不保存任何密钥。

```bash
# macOS / Linux
export DEEPSEEK_ API _KEY=你的密钥

# Windows PowerShell
$env:DEEPSEEK_ API _KEY="你的密钥"
```

可选变量：

```bash
export MODEL_ NAME=deepseek-chat        # 也可换成 deepseek-flash
export BASE _URL=https://api.deepseek.com
```

`.env.example` 只写了变量名与占位符，复制成 `.env` 后自行填写即可（`.env` 已被 `.gitignore` 忽略）。

2.运行

```bash
streamlit run app.py
```

浏览器打开终端提示的地址（默认 http://localhost:8501 ）。

Windows 也可以直接双击 `启动.bat`：固定 8502 端口、自动打开浏览器，窗口不要关闭（关窗口即停服务）。

没配 `DEEPSEEK_ API _KEY` 时程序照常启动，页面顶部显示「当前为离线模式，未调用大模型」，解读由本地规则模板生成并标注来源；调用失败（网络、鉴权、超时）会重试 1 次，仍失败自动降级为离线模板，降级原因显示在解读下方。

3.介绍三个页面

① 客户筛选台：顶部概览（总客户数、风险等级分布、违约人数、平均账户年龄）；侧边栏支持城市多选、风险等级多选、逾期次数下限、开户时长区间、余额区间、有无贷款、编号关键词搜索；表格列顺序固定，`risk_ level` 用绿/黄/红色块区分；选中客户后点「查看该客户风险解读」进入第②屏。

② 单客户风险解读卡：顶部为客户编号 + 等级色块 + 一句话摘要（未生成时是占位文案）；左区「数据事实」分三列展示 12 个字段；右区「系统自动标注的风险信号」共 7 条本地规则，每条附触发证据；下区「AI 业务解读」点击生成后输出固定三段——「一句话画像」「风险从哪来」「下一步动作」；生成后可追问，上下文只含该客户 12 个字段与本轮问答，超出数据范围会回答「现有数据无法判断」；输出中如出现数据里找不到的数字，会亮黄色提示条要求人工核对。

③ 批量行动清单：按当前筛选结果勾选客户（上限 30 个，支持「全选当前筛选」），清单包含客户 ID、风险等级、最需关注的一条信号、建议动作（电话核实 / 补充资料 / 降额观察 / 常规维护）及原因；可导出带时间戳的 Markdown 与 CSV。

运行记录 ：侧边栏「导出本次运行记录（Markdown）」按时间顺序导出每次调用（提示词全文、输出全文、模型名、是否降级、耗时、校验告警），可直接贴进报告。

## 提示词与输出校验

系统提示词（`core/prompt.py` 的 `SYSTEM _PROMPT`）大意：你是银行零售客户经理的风险解读助手；只能基于所给字段与规则信号作答；不得推断职业、收入来源、家庭、他行账户、征信等未提供的信息，缺什么就写「数据未提供」；不得修改风险等级；输出固定三段结构；中文、面向非技术读者；数字必须原样引用。

用户提示词把 12 个字段按「中文名（字段名）: 值 / 未提供」逐行传入，再附规则信号与证据，最后要求模型只做解释、不重新评级。

`core/verify.py` 用正则提取输出中的全部数字，与「客户字段值 + 规则派生数值（余额÷月均消费的倍数、月均消费×6）+ 0-24 的结构性小整数」比对；集合外的数字在解读下方用黄色提示条展示，并写入日志的「校验告警」。


## 目录结构

```
risk_ assistant/
├── app.py                  # 三个页面的界面与交互
├── core/
│   ├── _ _init_ _.py
│   ├── schema.py           # 字段中文名、单位、缺失处理与展示格式
│   ├── features.py         # 7 条本地规则，纯函数，可单独运行
│   ├── prompt.py           # 系统提示词常量与用户提示词拼装
│   ├── llm.py              # DeepSeek 调用（重试 1 次、超时 30 秒、离线判断）
│   ├── verify.py           # 输出数字校验，可单独运行看演示
│   └── batch.py            # 批量清单与导出
├── data/bank_ customers.csv # 只读数据
├── screenshots/            # 三屏运行截图
├── logs/run _log.jsonl      # 运行日志（自动创建，不入库）
├── README.md
├── 报告.md
├── requirements.txt
├── .env.example
└── .gitignore
```

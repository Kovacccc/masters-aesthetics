# 意在笔先（masters-aesthetics）

作者：Kovacccc 和 Claude

唐朝的张彦远讲画画，说"意存笔先，画尽意在"。意思先到了，笔才落下去；画完了，意思还留在那儿。

做网页也一样。一个人说"我想要安静一点"，他心里多半已经有一幅画了，只是说不出来。这个插件先去读那幅画，读懂了再动笔。

你说"庭有枇杷树，今已亭亭如盖矣"。它不画落叶，也不写想念。它看见的是，写的人只说树长大了，没说一句想她。所以页面上只有一扇旧窗，桌上的本子写到一半，十八年没人动过。树一年一年地长，影子爬上墙，屋里慢慢暗下来。

![从一扇旧窗里看出去，枇杷树长满了院子，影子落在白墙上；窗下的桌上摊着一本写到一半的本子](images/loquat.jpg)

你说"鲲之大，不知其几千里也"。它没有把鱼画给你看。黑的海上漂着一条点灯的小船，船底下的海床忽然动了，你才知道那是它的背。

![夜里的海面上停着一条点灯的小船，水底下一片片巨大的鳞，看不见头，也看不见尾](images/kun.jpg)

这两张是照着它画出来的示例页面拍的，里面的人和日子都是编的。

你不用懂设计，也不用会说行话。念一句诗，提一个人，说一种心情，都行。实在说不上来，就说"不太对"，它会先弄清是哪里不对，再去改那一处。

出题的是我，执笔的是 Claude。

---

原名「大师审美」。`masters-aesthetics` 是给程序认的编号，规范只收小写英文，所以没有跟着改。

把历代大师的诗、画、书法、园林、建筑与现代设计言论，还有各国普通人在自己的年代里做出来的样子，蒸馏成一套做界面的方法，让大模型：

1. **先把用户的想法弄清楚**（立意），再落成页面，而不是套一个通用模板。靠的是一套叫"两头一转"的读法，资料里没有的诗、人和说法也能读；用户举几个例子，它找的是背后的规矩，能推到别的主题；
2. **提升前台网站与后台管理系统的审美**：布局、字体、配色、层次、动效、文案；
3. **守住底线**：可达性、光敏与晕动安全、诚实、性能、前端安全、授权。

核心流程：相地 → 立意 → 定格 → 经营位置 → 骨法用笔 → 随类赋彩 → 气韵生动 → 镕裁与品鉴。

## 模型装上以后怎么走

一张工单从头用到尾，一步一关：

1. 模型先领一张工单（`assets/intent-brief.md`），走一步填一步；
2. 每一步写明只读哪几节、做什么、交出什么、怎么算过关、没过退回哪一步；
3. 过关要写出凭什么，光写"过"不算；同一关两次没过，就停下来问你一句，或写明假设；
4. 写完代码不算完：打开看，挑最刺眼的一处，查它错在哪一步，退回那一步改，再看，至少两轮；
5. 只在两处等你：读不准你的意思时，交付时。

有 Python 的环境里，`scripts/aesthetics.py card` 能查工单停在哪一步、差哪一格。它查不出好不好看，这一关还是要靠看。

## 项目结构

```
masters-aesthetics/
├── LICENSE                    授权：MIT
├── images/                    本页开头的两张图
├── .claude-plugin/
│   ├── plugin.json            Claude Code 插件清单
│   └── marketplace.json       让本仓库同时充当插件市场，便于团队安装
├── skills/
│   └── masters-aesthetics/    符合 Agent Skills 开放标准的 skill（核心）
│       ├── SKILL.md           主流程：一张工单走八步，每步的做法、过关和退回；底线、交付格式
│       ├── references/
│       │   ├── walkthrough.md     走一遍：一张真的填完的工单（第一次用先看这份）
│       │   ├── reading.md         读意：两头一转，读懂任何一种需求的方法
│       │   ├── canon.md           大师心法全集（按谢赫六法组织，注明出处）
│       │   ├── intent-lexicon.md  意象词典：用户的说法 → 格调 → 参数
│       │   ├── style-index.md     听意与风格联想词典：人名、作品、氛围词 → 提示词
│       │   ├── masters-east.md    大师人名卡·东方：一眼认出、名作画了什么、别搞错什么
│       │   ├── masters-west.md    大师人名卡·西方与世界：同上
│       │   ├── writings.md        诗文名篇卡：中国和外国的名篇，核对过的原句、怎么走、别搞错什么
│       │   ├── writers.md         诗人作家卡：一读就认出、写了什么、落到页面
│       │   ├── american-poetry.md 美国诗集卡：整本怎么搭、常见误读、诗和照片怎么配
│       │   ├── poetry-books.md    诗词集卡：中国和各国的诗集词集，看谁编的、头尾是什么、靠什么不散
│       │   ├── photographers.md   读照片与摄影师卡：五问、薇薇安·迈尔细读、一百多位中外摄影师、网页上的照片
│       │   ├── currents.md        读潮流与潮流卡：各国普通人在日子有变时怎么穿、怎么住、怎么画，按难处分
│       │   ├── tang-poems.md      唐诗三百首：按处境分，每首要紧的一句、其实在说什么
│       │   ├── screen-and-sound.md 电影、动画、音乐、游戏卡
│       │   ├── places-and-things.md 建筑园林、手艺器物、日用设计卡
│       │   ├── signs-and-days.md  字体海报与符号、节日习俗、神话传说卡
│       │   ├── poem-to-scene.md   读诗成画：一句诗 → 动势 → 首屏或背景；一篇文章 → 页面的走法
│       │   ├── painting-to-page.md 读画成页：山水、花鸟等画种 → 是哪一种 → 版式
│       │   ├── water.md           读水：诗人和画家各自的水 → 旋钮 → 页面
│       │   ├── craft.md           手艺与数值：字体、色彩、阴影、动效、暗色模式、文案
│       │   ├── page-patterns.md   前台与后台页面范式
│       │   ├── review.md          品鉴清单与报告模板
│       │   └── guardrails.md      底线细则
│       ├── scripts/
│       │   └── aesthetics.py      查工单 / 色板 / 字阶 / 对比度 / 样式审计（仅标准库）
│       └── assets/
│           ├── tokens.css         基础设计变量
│           └── intent-brief.md    立意卡（工单）模板，八步都填在这一张上
├── portable/
│   ├── masters-aesthetics.skill   安装文件（给 Claude 网页版和桌面版上传）
│   ├── masters-aesthetics.full.md 单文件完整版（给不支持 skill 的模型）
│   ├── masters-aesthetics.core.md 不含风格词典和各种查错用的卡的单文件版（给上下文较小的模型）
│   └── compact.md                 精简版（放进字数有限的自定义指令）
└── tools/
    ├── build_portable.py      修改 skill 后重新生成单文件完整版
    └── build_portable.ps1     同上，给没有 Python 的 Windows（逻辑相同）
```

## 安装与使用

### Claude Code（插件）

```bash
claude plugin marketplace add Kovacccc/masters-aesthetics
claude plugin install masters-aesthetics@aesthetics-market
```

第一行要从 GitHub 取文件，电脑上得先装好 [git](https://git-scm.com/downloads)。

不想装 git，就在仓库首页点绿色的 Code，选 Download ZIP。解压以后，把第一行最后换成文件夹的位置（打开就能看见 README.md 的那一层），例如 `./masters-aesthetics-main`，第二行不变。

装好后会在相关任务中自动触发，也可以手动调用 `/masters-aesthetics:masters-aesthetics`。
只想当普通 skill 用，也可以把 `skills/masters-aesthetics/` 整个文件夹复制到 `~/.claude/skills/`（个人）或项目的 `.claude/skills/`（团队）。

### Claude 网页版和桌面版

先下载 [masters-aesthetics.skill](https://github.com/Kovacccc/masters-aesthetics/raw/main/portable/masters-aesthetics.skill)，再上传到管理 skill 的地方。它就是 `skills/masters-aesthetics/` 打成的包。

### 其他支持 Agent Skills 标准的智能体

`skills/masters-aesthetics/` 符合 [Agent Skills 开放标准](https://agentskills.io/specification)（SKILL.md + references/ + scripts/ + assets/）。把这个文件夹放到该工具的 skills 目录即可，具体位置见各工具的文档。

### 不支持 skill 的模型或工具

先看装不装得下。三份单文件版差得很远：

| 文件 | 多长 | 少了什么 |
|---|---|---|
| `portable/masters-aesthetics.full.md` | 约 33.1 万字 | 什么都没少，但很多模型一次装不下 |
| `portable/masters-aesthetics.core.md` | 约 9.4 万字 | 风格词典，和各种查错用的卡（人名、诗文、诗集、潮流、电影、器物、节日等） |
| `portable/compact.md` | 约 1400 字 | 只留八步、过关和底线 |

| 场景 | 用法 |
|---|---|
| 能自己翻文件的编码助手 | 把 `skills/masters-aesthetics/` 放进项目，在规则文件（例如 AGENTS.md）里写一句"做页面之前，先读它的 SKILL.md"。不要把长的那两份整份贴进规则文件，每次对话都会从头读一遍 |
| 网页版聊天的"项目 / 知识库 / 自定义助手" | 把 `full.md` 作为知识文件上传；传不上去，换 `core.md` |
| 通过 API 调用 | 把 `core.md` 作为 system prompt；模型装得下，再换 `full.md` |
| 装不下 `core.md` 的模型、字数有限的自定义指令 | 粘贴 `compact.md` |

### 还没试过的

到现在只在 Claude 上用过，别的模型还没试。手机的宽度是在电脑上看的，没拿真手机试过。那两行安装命令，用电脑里的文件夹装成功过，从 GitHub 地址直接装还没试。

## 怎么提需求效果最好

- "我想做一个茶叶品牌的官网，感觉要安静、有书卷气，参考某某网站的留白，但别那么冷。"
- "帮我审一下这个后台订单列表页，看着很乱，说不上哪里不对。"
- "把这个数据看板改得高级一点，现在颜色太多了。"
- "做个冥想 App，要莫奈那种感觉。"（可以直接说画家、作家、电影、流派或一种心情）
- "活动页想要齐白石的虾那种。"（点到具体的人或具体的画，模型会先查这位大师的人名卡，再说出它理解的画面）
- "首页要'疑是银河落九天'那种感觉。"（念一句诗也行，模型会先复述它读到的画面，再动手）
- "民宿的首页，要像桃花源记那样。"（说一整篇文章也行，模型会照它的次序安排页面，不是贴满桃花）
- "民宿网站，想要山水画风格。"（只说画种也行，模型会先说出它理解的是哪一种山水，让你纠正）
- "关于我们那一页，想要薇薇安·迈尔那种。"（点到摄影师也行，模型学的是她站在哪、裁掉什么，不会拿她的照片来贴）
- "想要八十年代那种感觉。"（说一个年代、一股潮流也行，模型会先问是哪里的八十年代，再去看那几年的人缺什么、忽然有了什么，不是加一层做旧的滤镜）
- "想要紫砂壶那种感觉。"（说一件东西、一座房子、一部电影、一首曲子、一个节日也行，模型学的是它怎么做成的，不会把花纹贴上去）
- "不太对。"（说不清哪里不对也行，模型会先弄清是意思不对、样子不对还是卡顿，只改那一层）

模型会先用一句话复述它读到的意思，说不准时给出两张小样或一个问题，再动手；交付时附上"意→象→形 对照表"，说明你的每个想法体现在页面的哪里。

## 脚本（可选，需要 Python 3.8+）

```bash
cd skills/masters-aesthetics
python scripts/aesthetics.py card 工单.md
python scripts/aesthetics.py palette --seed "#3b5bdb"
python scripts/aesthetics.py scale --base 16 --ratio fourth --cjk
python scripts/aesthetics.py contrast "#6b7280" "#ffffff"
python scripts/aesthetics.py audit ../../your-project/src
```

脚本只读取你指定的文件、只向终端输出，不联网、不改文件。插件里没有 hooks、MCP 服务或会自动运行的代码；`tools/` 下的两个打包脚本只写 `portable/` 里的两个单文件版。

## 自定义

- 想加入你喜欢的大师或流派：在 `references/canon.md` 对应的六法小节里加一条"出处 → 要点 → 界面做法"。
- 想改流程：步骤、过关和退回写在 `SKILL.md`，格子写在 `assets/intent-brief.md`，`scripts/aesthetics.py` 里的 CARD 列着同样的格名，三处要一起改。
- 不必为了新的诗、新的人或刚画好的一页去加资料：读懂靠 `references/reading.md` 的五步，排成版面靠同一份第 7 节的五条。推得出来的，画完就完；推不出来，才去改那一条，不往后加。下面几种资料只用来查错和取参数。
- 想让某个名字或词语指向某种风格：在 `references/style-index.md` 对应的表里加一行，或在已有那一行的"联想词"里补一个词。只是多一个人名时，加到第 12 节"人名速查"就够了。
- 想让模型更准地认识某位大师：在 `references/masters-east.md` 或 `references/masters-west.md` 对应的表里加一行，把那幅画里真有的东西写清楚。
- 想补一篇文章或一位作家：在 `references/writings.md` 或 `references/writers.md` 对应的表里加一行，原句先到维基文库核对。
- 想补一位摄影师或一本诗集：在 `references/photographers.md`、`references/poetry-books.md`（美国的在 `references/american-poetry.md`）对应的表里加一行；没看到原作、没查实的，名字后面加 ○。
- 想补一股潮流：在 `references/currents.md` 对应的难处下面加一行，先写清那几年日子怎么了；多半凭回忆的，名字后面加 ○。
- 想补一首唐诗、一部电影、一件器物或一个节日：在 `references/tang-poems.md`、`references/screen-and-sound.md`、`references/places-and-things.md`、`references/signs-and-days.md` 对应的表里加一行；没找到来源核对的，名字后面加 ○。
- 想加入团队常用的说法：在 `references/intent-lexicon.md` 的速查表里加一行。
- 改完后运行 `python tools/build_portable.py` 重新生成单文件版（Windows 没有 Python 时：`powershell -File tools/build_portable.ps1 -Root .`）。`portable/masters-aesthetics.skill` 不会跟着更新，要把 `skills/masters-aesthetics/` 整个文件夹重新压成 zip，再改名换上去。

## 关于引文

古典文献引文出自公有领域的原著；现代设计师与作家的观点均为转述，只保留极短的原话。带"相传"的出处存疑。

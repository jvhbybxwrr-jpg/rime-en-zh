# 英打中文 · RIME 输入方案包（打英文，出中文）

在任何 App（微信、QQ、备忘录……）里**打英文，出中文**。打字练英语，发送是中文。全部离线运行，不联网、不上传。

本包不是独立 App，是给开源输入法框架 **RIME（中州韵）** 用的方案包，装在现成输入法里使用。包含两个方案：

## 方案一：英打中文·整句（v2.0 新增，Windows 小狼毫实测）

打**一整句英文**，候选第 1 个实时给出**整句中文翻译**，回车整句上屏：

- 例：`i want to go home today` → 候选 1「我今天想回家」，回车上屏
- 空格是继续打下一个词，不会断句；边打边译，打完一句再回车
- 正在打的词有英文补全候选，右边小字是它的中文意思（如 `happy 〈开心〉`），按数字键选补全——只补词，不提前上屏
- 最后一个候选是英文原文，想发英文时选它
- 单词打错自动纠正（真拼写错误才纠；cannot、wont 等语法词和 watching、went 等动词变形不会被乱纠）
- 翻译词库：**12,501 个词条 + 513 条短语搭配**（含短语动词如 `turn off` → 关掉、`take care of` → 照顾）
- 翻译方式：本地规则引擎（分析—转换—生成），擅长日常简单句；复杂长句是近似翻译，仅供参考

**反查模式**（整句方案内按 `Ctrl+Space` 或 `F9` 切换）：打拼音出中文，跟普通拼音输入法一样选词，候选右边小字标注英文意思（如 参与 `participation`、火车 `train`），想不起英文单词时反查；简体优先；再按一次切回整句模式。

## 方案二：英打中文（逐词，v1.1，全平台）

逐个词打英文、候选出中文：

- 词库：**11,000 个英文单词**，多义候选最多 4 个（如 `play` → 玩 / 游戏 / 播放）
- 词形变化 14,465 条（`went` → 去、`children` → 孩子们）
- 短语连写：`thankyou` → 谢谢你，`goodmorning` → 早上好

## v2.0 更新说明

- 新增**整句模式**（Lua 引擎）：整句实时翻译、选词候选带中文注释、拼音反查带英文注释
- 整句词库由 4,974 扩到 **12,501 词**，短语搭配 256 → **513 条**
- 按问题类别系统修复：方位介词（在图书馆读书）、否定（cannot 不再丢）、短语动词变形匹配、疑问句型、最高级、时间顺序、表语所有格、地点前置语序等
- 纠错器加禁区：语法词与动词变形永不“纠正”（修掉了 cannot 被误纠成 cannon 的问题）

## 文件说明

| 文件 | 作用 |
|---|---|
| `en_sent.schema.yaml` + `rime.lua` + `lua/` | 整句方案与翻译/反查引擎（7 个 Lua 文件，缺一不可） |
| `en_zh.dict.yaml` + `en_zh.schema.yaml` | 逐词方案（47,616 条） |
| `default.custom.yaml.example` | 方案列表配置示例（整句在第一位） |
| `build/` | 词库与反查数据的构建脚本（ECDICT / CC-CEDICT 数据加工） |

## 安装（Windows 小狼毫，整句+逐词）

1. 从 [RIME 官网](https://rime.im) 安装小狼毫（Weasel）
2. 下载本页 Release 的 zip 解压
3. 右键任务栏小狼毫图标 →「用户文件夹」，把解压出的全部文件放进去（`lua` 文件夹整体放入，不要改名）
4. 若用户文件夹里没有 `default.custom.yaml`：把 `default.custom.yaml.example` 改名为 `default.custom.yaml` 放进去；已有的话，把其中 `schema_list` 合并为：en_sent、en_zh、luna_pinyin_simp
5. 右键小狼毫图标 →「重新部署」
6. 按 F4（或 Ctrl+`）在方案菜单选「英打中文·整句」，打 `i want to go home today` 验证：候选 1 应是「我今天想回家」

> 让 AI 助手带你装：仓库里有 `豆包安装提示词-v2.0.md`，把全文复制给豆包，它会一步一步带你完成安装。

## 安装（手机，仅逐词方案）

- iPhone：仓鼠输入法（Hamster）导入 `en_zh.dict.yaml` + `en_zh.schema.yaml`，重新部署后勾选「英打中文」
- Android：同文输入法（Trime）同上
- 整句方案依赖 librime-lua，目前仅在 Windows 小狼毫上实测

## 已知限制

- 整句翻译是规则引擎，面向日常简单句；从句嵌套、专业文本的译文可能不自然
- 扩词的部分词条取的是词典首义，个别词义项不够准（如有发现欢迎提 issue）
- 反查注释来自词典反查与逐字直译兜底，生僻组合词的注释是字面直译

## 数据来源与致谢

- 英汉词库与多义数据：[ECDICT](https://github.com/skywind3000/ECDICT)（MIT）
- 反查数据：ECDICT 反查 + [CC-CEDICT](https://www.mdbg.net/chinese/dictionary?page=cedict) + 本项目词库
- 繁简转换表：[OpenCC](https://github.com/BYVoid/OpenCC) TSCharacters
- 拼音候选来自 RIME 自带朙月拼音（luna_pinyin_simp）

## License

MIT（见 LICENSE；数据来源各自遵循其原始许可）

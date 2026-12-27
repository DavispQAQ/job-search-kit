# 澳洲求职助手框架

让 Claude Code 或 Codex 按同一套规则帮你找岗位、核实在招情况、逐岗改简历和准备申请，并用一个本地桌面程序（Job Tracker）记录进度。仓库里只有框架，不含任何人的求职数据。

## 开始使用（Windows）

1. 安装 [Claude Code](https://code.claude.com/docs) 或 Codex，再安装 uv 和 Git：

   ```powershell
   winget install --id astral-sh.uv -e
   winget install --id Git.Git -e
   ```

2. 重新打开终端，把仓库下载到本机并进入文件夹：

   ```powershell
   git clone https://github.com/DavispQAQ/job-search-kit.git
   cd job-search-kit
   ```

3. 运行设置脚本。它会安装依赖、创建空数据库并生成 `Job Tracker.exe`：

   ```powershell
   powershell -ExecutionPolicy Bypass -File setup.ps1
   ```

4. 在这个文件夹里启动 `claude`（或 `codex`），说「帮我完成首次设置」，并把现有简历发给它。它会问你目标岗位、城市、签证等信息，填好个人档案和主简历。

需要 Agent 替你查看网页和填表时，另外安装 Claude in Chrome 扩展。

## 平时怎么说

| 你说 | 它做 |
| --- | --- |
| 拉最新的表 | 复查已有岗位，搜索并核实新岗位，更新 Job Tracker |
| 今天先投哪几个 | 重新打开原帖核实，给出推荐 |
| 针对这个岗位改简历 | 制作该岗位的简历和申请材料，不提交 |
| 帮我投这些岗位 | 准备好后先给你确认，你同意才提交 |
| 查一下最近的行业活动 | 核实时间、费用和报名状态，可存入活动日历 |

## 文件说明

| 位置 | 内容 |
| --- | --- |
| `CLAUDE.md`、`AGENTS.md` | Agent 入口 |
| `求职管理/规则/RULES.md` | 通用流程规则 |
| `求职管理/规则/个人档案.md` | 你的信息和偏好，设置后生成 |
| `求职管理/规则/操作技巧.md` | 核岗、填表、导出 PDF 的方法 |
| `求职管理/模板/主简历.html` | 你的简历主模板，设置后生成 |
| `求职管理/岗位简历/` | 每个岗位单独的材料 |
| `求职管理/JobTracker/` | 桌面程序和数据接口，见[使用说明](求职管理/JobTracker/使用说明.md) |

## 隐私

简历、数据库、个人档案、岗位材料和 `个人文件/` 都已写入 `.gitignore`，只保存在你的电脑上，也就没有云端备份。请自己定期备份整个文件夹。

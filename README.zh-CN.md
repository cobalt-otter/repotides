# RepoTides

[English](README.md) · [交互演示](https://cobalt-otter.github.io/repotides/) · [看分段演示](https://cobalt-otter.github.io/repotides/tour/zh.html) · [参与贡献](CONTRIBUTING.md)

**合并这次改动之前，还有哪些文件值得一起检查？** RepoTides 读取本地 Git 历史，找出经常与当前文件一起修改的路径。你可以查看每条建议对应的提交，了解谁参与过这些改动，也可以打开一份离线 HTML 报告，探索整个仓库。

在[虚构的徒步路线规划项目](docs/index.html)中，`core/routing/router.ts` 出现在 217 次符合统计条件的提交中，**其中 154 次也改动了 `tests/routing/router.test.ts`**。点击 71% 这一行，即可核对原始提交，还能继续查看测试文件或同一提交中的其他路径。

[![RepoTides 展示一年的仓库活动、频繁改动的文件以及建议检查路由测试的依据](docs/preview.png)](https://cobalt-otter.github.io/repotides/)

## 在本地试用

使用 Linux 或 macOS、Python 3.10 及以上版本、Git 2.36 及以上版本。命令行工具只依赖 Python 标准库和本地 Git，无需 GitHub 账号、服务器、JavaScript 构建工具或其他 Python 运行时依赖。

可直接[下载单文件命令行工具](https://github.com/cobalt-otter/repotides/releases/latest/download/repotides.pyz)，用 Python 运行，无需安装包。也可以[下载示例 HTML](https://github.com/cobalt-otter/repotides/releases/latest/download/repotides-demo.html)，双击离线体验。

```sh
python3 -I repotides.pyz review /path/to/repository --staged
python3 -I repotides.pyz report /path/to/repository -o history.html
```

### 从源码运行

```sh
# 在源码根目录运行。生成演示只需要 Python。
python3 -m repotides demo -o sample.html
python3 -m repotides report /path/to/repository -o history.html
python3 -m repotides review /path/to/repository --staged
```

用现代浏览器直接打开 HTML 文件即可。筛选、查看证据等操作都在本地完成。要安装 `repotides` 命令，可在虚拟环境中运行 `python3 -m pip install .`，或使用 `pipx install .`。下文使用已安装的命令。在源码根目录，也可以将其替换为 `python3 -m repotides`。

## 审查一次改动

```sh
# 在待分析的仓库根目录运行，或在 review 后面指定仓库根目录。
repotides review --staged
repotides review --diff 'main...HEAD' --limit 5
repotides review --diff 'HEAD~1..HEAD' --format json -o review.json
repotides review --file src/router.ts --file src/graph.ts --ref main
```

| 输入 | 本次审查涉及的路径 | 作为依据的历史 |
| --- | --- | --- |
| `--staged` | 暂存区相对 HEAD 的改动，忽略未暂存和未跟踪的文件 | HEAD，必须已有提交 |
| `--diff A..B` | 两个本地提交的文件树之间的净变化 | A |
| `--diff A...B` | 唯一合并基点到 B 的净变化 | 合并基点 |
| `--file PATH` | 相对于仓库根目录的精确路径，可重复指定，不展开通配符 | `--ref` 或 HEAD |

审查分支时建议用三个点，避免分支自身的改动成为推荐依据。两个点始终使用 A 的历史，即使 A 已包含 B。文件移动前后的路径都会列入本次审查，不会再推荐已改动的路径。路径以短横线开头时可写为 `--file=-odd`。运行期间不会切换分支或拉取远程数据。

每条建议都给出关联最强的源路径、共同改动占比、排序分数、共同提交中最常出现的三位作者，以及**所有支持该建议的提交 ID**。终端显示前 12 位，JSON 保留完整 ID，并在 `evidence` 中对证据去重。`presentAtBaseline: false` 表示该历史路径在作为依据的基准提交中已不存在。同一路径也可能曾被不同文件使用，采取行动前请核对实际改动。

自动化脚本可以使用 `--format json`，默认输出到标准输出。下面的例子只列出基准版本中仍然存在的路径及其共同提交次数。

```sh
repotides review --diff 'main...HEAD' --format json |
  python3 -c 'import json,sys
for p in json.load(sys.stdin)["suggestions"]:
    if p["presentAtBaseline"]:
        print(repr(p["path"]), p["shared"])'
```

没有建议时返回空列表，命令仍然成功。找不到版本、合并基点有歧义、参数无效或输出文件冲突时返回非零退出码。完整选项见 `repotides review -h`。

## 在 GitHub Actions 里审查拉取请求

把下列内容保存为 `.github/workflows/related.yml`。任务摘要最多列出五个建议检查的文件、共同修改次数和部分提交 ID。无需传入令牌，也不需要写入或评论权限。

```yaml
name: Related files
on: pull_request
permissions:
  contents: read
jobs:
  related:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803 # v6.1.0
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: cobalt-otter/repotides@v0.1.0
```

默认从拉取请求两端的唯一合并基点开始回看历史。其他事件可以显式传入完整的 `base` 和 `head` 提交 ID。仓库需检出到工作区根目录，环境需含 Python 3.10+ 和 Git 2.36+。如需固定版本，可将示例中的标签换成核验过的发布提交 ID。

`count` 是实际展示的建议数。输出 `coverage` 为 `complete` 时代表扫描完整，浅克隆或扫描被截断时为 `partial`。在差异字节限制内，涉及超过 200 条路径的改动会标为 `skipped`。缺少提交或存在多个合并基点会导致步骤失败。**任务摘要会显示文件路径和短提交 ID**，不包含作者姓名和提交说明。

## 阅读报告

```sh
repotides report . --ref main --max-commits 8000 -o history.html
repotides report . --anonymize --format json -o history.json
```

- **活动趋势** · 色带厚度表示每个时间段内的文件改动次数或增删行数。曲线在最多 52 个时间段之间插值。悬停查看数值，或聚焦图表后用方向键检查。点击或按 Enter 放大某一时间段。预设时间范围以扫描到的最新 UTC 提交日期为终点，自定义范围包含首尾两天。
- **热点文件（Hotspots）** · 从图例或 Folders 列表进入目录。可按提交次数、增删行数、最近活跃时间或名称排序。按 `/` 搜索当前列表。每行小图独立缩放，展示提交次数。Touches 按每次提交中涉及的文件条目计数，Churn 为新增行数与删除行数之和。
- **一起检查（Also review）** · 选择文件，点击关联路径即可核对共同提交。展开提交可查看完整 ID 和所有变更路径。目录筛选只缩小图表和列表的范围。关联分析覆盖同一时间段内的整个仓库，以便找到其他目录中的测试。
- **贡献者（People）** · 查看作者的提交和近期参与该文件的贡献者。按作者名称原样分组，不使用邮箱或 mailmap。别名、重名和机器人都会影响统计结果。这些信息可以帮助了解背景，不能用来判断责任归属、可用时间或绩效。
- **JSON** · `report` 导出版本为 1 的数据，包含历史覆盖范围、带路径明细 `changes` 的 `commits`，以及 `files` 汇总表。二进制文件的行数为 `null`。浏览器中的 Export JSON 导出全部内嵌历史，不受筛选影响，也不包含另行计算的 `files` 表。

HTML 默认写入 `repotides.html`。指定 `-o -` 可写入标准输出。只有明确传入 `--force` 才会替换已有文件。处理敏感历史时，建议将报告保存到仓库外的目录。

## 关联文件如何排序

对非合并提交进行统计。设改动所选文件 A 的提交数为 `a`，改动候选文件 B 的提交数为 `b`，同时改动两者的提交数为 `s`。当提交中的路径条目数超过 `--bulk-limit` 时，关联分析会完全排除该提交，但活动报告仍会统计它。阈值默认为 40，最大为 100。

| 指标 | 计算方法 |
| --- | --- |
| 显示的占比 / JSON 中的 `confidence` | `s / a` |
| Jaccard 相似度 | `s / (a + b − s)` |
| 排序分数 | `Jaccard × s / (s + 2)` |

频繁出现在各种改动中的文件会扩大并集。最后的系数降低了小样本的权重。例如 `a = 3`、`b = 3`、`s = 2` 时，占比约为 67%，分数为 0.25。占比高的候选文件也可能排在证据更充分的文件之后。历史关联无法证明存在依赖关系，也不能直接作为预测概率。

默认至少需要两次共同提交。HTML 最多展示 20 个关联文件。命令行支持 `--min-shared` 和 `--limit`，后者默认 10，最大 50。有多个源路径时，每个候选文件只保留关联最强的一对作为解释。分数相同时优先选择共同提交较多的结果，再按路径排序。

## 范围、隐私和限制

- **输出文件含有历史数据。** HTML 包含仓库目录名、版本、完整提交 ID、UTC 日期、作者名称、提交标题、路径和统计值。不导出文件内容、补丁或单独的邮箱字段。名称和标题本身仍可能包含敏感信息。`--anonymize` 会替换作者名称并清空提交标题，但路径和提交 ID 仍可用于识别项目。分享前请检查完整文件。
- **只读扫描。** 请指定仓库根目录、关联工作树根目录或裸仓库。Git 在原仓库中解析本地版本。日志、差异、合并基点和路径检查使用临时裸 Git 目录，读取原对象库，审查暂存区时还会读取索引。工具禁用外部 diff、文本转换、可选锁、钩子和延迟拉取。受仓库自定义差异驱动和工作树属性影响，其他工具的结果可能不同。请使用可信仓库和更新过的 Git。本工具无法隔离恶意对象库。
- **历史覆盖范围。** 沿所选版本的所有父分支遍历，跳过合并提交及其中独有的冲突解决。浅克隆会跳过边界提交，避免将整棵文件树误算为新增。缺少对象的部分克隆可能扫描失败。空仓库会生成空报告。不分析未暂存文件内容或子模块内部历史。
- **路径。** Git 以 50% 相似度识别重命名，穷举匹配的候选数量限制为 200。识别到重命名时按新路径计数，并显示原路径链接，不会自动合并历史。二进制文件也可以参与关联分析。路径以 NUL 分隔，保留空白字符。非 UTF-8 字节在 JSON 中使用代理码位转义，部分读取器可能拒绝这类数据。界面会转义控制字符。作者名称最多保留 256 个字符，提交标题最多 240 个字符。
- **资源限制。** 默认按 Git 日志顺序读取前 5,000 个非合并条目，最多可设为 20,000。扫描达到 100,000 条文件改动或 32 MiB 日志输出时会停止，只保留完整提交。请检查 `truncated` 和 `shallow`。单次超大导入可能导致没有可用历史。一次审查最多接受 200 个不同输入路径和 2 MiB 的差异路径输出。不支持超过 8 KiB 的超长路径。Git 自身的 CPU、内存和对象读取开销取决于仓库。

## 复现与贡献

```sh
python3 -m unittest discover -v
python3 -m repotides demo -o docs/index.html --force
uv build
```

仓库内的静态页面可以部署到 `/repotides/`，也可以直接打开。演示使用 1,344 次虚构提交，可重复生成，不读取任何 Git 仓库。浏览器测试和 wheel 验证步骤见 [CONTRIBUTING.md](CONTRIBUTING.md)。[MIT](LICENSE) © 2026 cobalt-otter。

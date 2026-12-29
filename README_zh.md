# SerpApi QwenPaw 插件

[English](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/README.md) | 中文

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/LICENSE)

让 [QwenPaw](https://github.com/agentscope-ai/QwenPaw) 智能体通过 [SerpApi](https://serpapi.com/) 获取实时搜索结果。安装本插件后，QwenPaw 可以搜索 Google、Bing、百度、Amazon、YouTube、Google 地图以及[其他 200 多个搜索引擎](https://serpapi.com/search-engine-apis)，还能读取网页、列出网站链接和爬取网站。

从插件市场安装：在 QwenPaw 控制台打开**设置** → **扩展** → **插件**，切换到**插件市场**标签页，搜索 **SerpApi**，然后点击**安装**。

接着在**设置** → **环境变量**中添加你的 SerpApi API Key。还没有 Key 的话，可以[免费注册](https://serpapi.com/users/sign_up)获取。

## 安装与配置

1. 获取 API Key。[注册 SerpApi 账号](https://serpapi.com/users/sign_up)或登录，然后在 [serpapi.com/manage-api-key](https://serpapi.com/manage-api-key) 复制你的 Key。

2. 安装插件。在 QwenPaw 控制台打开**设置** → **扩展** → **插件**，切换到**插件市场**标签页，搜索 **SerpApi**，然后点击**安装**。无需重启 QwenPaw。

3. 添加 API Key。在**设置**中打开**环境变量**，新增一个名为 `SERPAPI_API_KEY` 的变量，将复制的 API 密钥粘贴到变量值一栏，然后保存。

4. 新建一个对话。

QwenPaw 自带 `web_search` 工具，它使用的是其他搜索服务。如果希望所有网页搜索都通过 SerpApi 进行，请在**设置**中打开智能体的**工具**页面，关闭 `web_search`。

## 试一试

直接用自然语言提问，QwenPaw 会自动选择合适的搜索引擎。

- “在网上搜索 Python 3.15 的发布说明。”
- “查找时代广场附近评分最高的咖啡店。”
- “给我看看可重复使用火箭的最新新闻。”
- “在百度上搜索北京咖啡馆推荐。”
- “在 Amazon 上找 15 美元以下的 USB-C 数据线。”
- “查找金奈近期的活动。”
- “查找京都的四星级酒店，下个月入住五晚。”
- “查找新加坡的下一场铁人三项比赛。”
- “比较下个月从 JFK 飞往 LAX 的直飞航班。”
- “阅读 https://www.python.org/about/ 并总结内容。”
- “列出 docs.python.org 的页面，并找出与 asyncio 有关的页面。”

## QwenPaw 能做什么

| 你的需求 | QwenPaw 使用的工具 | SerpApi API |
|---|---|---|
| 网页结果、地点、新闻、商品、航班、酒店、视频等 | `serpapi_search` | [搜索引擎 API](https://serpapi.com/search-engine-apis) |
| 读取网页、列出网站的链接或爬取网站 | `serpapi_extract` | [Extract API](https://serpapi.com/extract-api) |
| SerpApi 支持的引擎及其参数 | `serpapi_engines` | 无。引擎列表随插件一同提供。 |

一个 API Key 即可使用以上全部功能。搜索和读取网页会消耗 [SerpApi 套餐](https://serpapi.com/pricing)中的搜索额度。缓存结果和引擎查询不消耗额度，你可以在[控制面板](https://serpapi.com/dashboard)查看用量。

结果默认以 JSON 格式返回。如果想要更简短、更易读的结果，可以要求返回 Markdown。

## 网页提取

QwenPaw 可以通过三种方式读取网络内容：

- 读取单个网页。让 QwenPaw 读取或总结某个 URL。
- 列出网站链接。QwenPaw 会得到该网站的页面列表。
- 爬取网站。QwenPaw 会沿着网站内的链接逐页读取。

爬取网站前请注意：

- 每提取一个页面消耗一个搜索额度。默认最多提取 10 个页面，上限可以调高到 100。提取失败的页面和缓存的响应不消耗额度。
- 需要 JavaScript 才能显示内容的页面，返回的内容可能不完整。
- SerpApi 遵守各网站的 `robots.txt`，会跳过网站禁止抓取的页面。

详情请见 [Extract API 文档](https://serpapi.com/extract-api)。

## 限制搜索次数

默认情况下，智能体会根据需要搜索任意多次来回答你。如需设置上限，请在**设置**中打开**环境变量**，新增一个名为 `SERPAPI_MAX_SEARCHES_PER_REQUEST` 的变量，并将变量值设为一个不小于 1 的整数，例如 `5`。

- 上限按单次请求计算，即智能体为回答一条消息所做的全部操作。下一次请求会重新开始计数，因此它不是每日或每月的上限。
- 如果智能体把任务交给另一个智能体，后者的工作算作一次单独的请求，单独计数。
- 每一次发送到 SerpApi 的搜索和网页读取都计为一次，包括 SerpApi 从缓存返回的结果。
- 爬取按最多可提取的页面数计算。插件会把爬取的页面数降到本次请求剩余的搜索次数以内。
- 引擎查询不计入次数。

当一次请求达到上限时，插件不会再向 SerpApi 发送任何请求，并会让智能体根据已有的结果作答。删除该变量即可取消限制。

## 你的数据

- 插件会把你的搜索关键词、搜索选项（如地点、日期和筛选条件）以及你让 QwenPaw 读取的 URL，连同你的 API Key 一起发送到 `https://serpapi.com/search`。除此之外，它不会连接任何其他服务。
- 每次搜索和网页抓取都由 SerpApi 的服务器执行，因此你读取的网站收到的是来自 SerpApi 的请求，而不是来自你的设备的请求。
- QwenPaw 会把 `SERPAPI_API_KEY` 和其他环境变量一起加密保存。在结果和错误信息交给模型之前，插件会先去掉其中的 Key。
- 插件不收集遥测数据，不运行 shell 命令或后台进程，也不读取你的任何文件。

SerpApi 收到的请求适用其[隐私政策和服务条款](https://serpapi.com/legal)。

## 更新或卸载

有新版本时，在**设置** → **扩展** → **插件**的**已安装插件**标签页中，SerpApi 旁边会出现**更新**按钮，点击即可更新。

如需卸载插件，请在同一标签页点击 SerpApi 旁边的**卸载**，或运行：

```bash
qwenpaw plugin uninstall serpapi
```

卸载插件后，API 密钥仍会保留在环境变量中。如需删除，请前往「环境变量」，手动删除 `SERPAPI_API_KEY`。

## 常见问题

| 现象 | 解决方法 |
|---|---|
| `SERPAPI_API_KEY is not set` | 按照“安装与配置”的第 3 步，在**环境变量**中添加 `SERPAPI_API_KEY`。 |
| `SerpApi rejected the API key` | 在 [serpapi.com/manage-api-key](https://serpapi.com/manage-api-key) 重新复制 Key，并替换**环境变量**中保存的值。 |
| `SerpApi quota exhausted` | 你的套餐搜索次数已用完，或达到了每小时上限。请查看[控制面板](https://serpapi.com/dashboard)。 |
| `Search limit reached` | 本次请求已用完 `SERPAPI_MAX_SEARCHES_PER_REQUEST` 允许的搜索次数。再发送一条消息即可继续，或在**环境变量**中调高该数值。 |
| 智能体用 `web_search` 而不是 SerpApi 进行搜索 | 在**设置**中打开智能体的**工具**页面，关闭 `web_search`，然后新建一个对话。 |
| 智能体没有 SerpApi 工具 | 确认 SerpApi 出现在**设置** → **扩展** → **插件**的**已安装插件**标签页中，并且智能体的**工具**页面已开启 `serpapi_search` 和 `serpapi_extract`。然后新建一个对话。 |
| `produced no content for 30s` | 模型过了很久才开始回答，使用本地模型时可能出现这种情况。启动 QwenPaw 时设置更长的等待时间，例如 `QWENPAW_LLM_STREAM_FIRST_CONTENT_TIMEOUT=120 qwenpaw app`。 |
| 安装时出现兼容性警告 | 请升级 QwenPaw。本插件需要 QwenPaw 2.3.0 或更高版本。 |

遇到其他问题，请[提交 issue](https://github.com/serpapi/serpapi-qwenpaw-plugin/issues)。

## 其他安装方式

插件市场适用于大多数情况。其余情况可以使用下面的方式。

### 通过 URL 安装

每个[发布版本](https://github.com/serpapi/serpapi-qwenpaw-plugin/releases)都附带插件的 ZIP 文件。在**设置** → **扩展** → **插件**中点击**安装插件**，然后把下面的 URL 粘贴到**从 URL 安装**中：

```text
https://github.com/serpapi/serpapi-qwenpaw-plugin/releases/latest/download/serpapi-qwenpaw-plugin.zip
```

也可以把下载好的 ZIP 文件拖到**安装插件**对话框中。

### 通过命令行安装

```bash
qwenpaw plugin install https://github.com/serpapi/serpapi-qwenpaw-plugin/releases/latest/download/serpapi-qwenpaw-plugin.zip
```

如果 QwenPaw 正在运行，这条命令会把插件安装到运行中的应用里。更新时，在同一条命令后面加上 `--force`。

### 从 GitHub 安装

如果想在改动正式发布前试用，可以安装本仓库 `master` 分支上的代码：

```bash
qwenpaw plugin install https://github.com/serpapi/serpapi-qwenpaw-plugin/archive/refs/heads/master.zip --force
```

## 了解更多

- [SerpApi 搜索引擎 API](https://serpapi.com/search-engine-apis)
- [SerpApi MCP 服务器](https://github.com/serpapi/serpapi-mcp)
- [QwenPaw 插件文档](https://github.com/agentscope-ai/QwenPaw/blob/main/website/public/docs/plugins.zh.md)

## 参与贡献

开发环境配置、测试和发布流程请见 [CONTRIBUTING.md](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/CONTRIBUTING.md)（英文）。

## 许可证

[MIT](https://github.com/serpapi/serpapi-qwenpaw-plugin/blob/master/LICENSE)

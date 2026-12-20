# glasses-search

[English](../README.md) | [한국어](README.ko.md) | [日本語](README.ja.md) | **简体中文** | [Español](README.es.md) | [Português (Brasil)](README.pt-BR.md)

在 **32 列 × 8 行的智能眼镜模拟器**上阅读网站发布的页面摘要。输入页面网址，即可查看标题、摘要、来源以及发布方核实该项信息的日期。客户端在本地运行，无需 AI 模型。

当前的实验版（MVP）支持终端和桌面窗口。[DeviceAdapter](../glasses/display.py) 定义了向显示设备传递单帧内容的接口。尚未接入或测试实体眼镜和设备 SDK。

## 离线试用

在仓库根目录运行以下命令。客户端只使用 Python 标准库，已在 Python 3.13 上测试。[两个虚构网站的示例](../glasses/samples.py)均可离线运行。

```sh
python -B -m glasses --demo library
python -B -m glasses --demo trail
```

图书馆示例提供了核实日期。步道示例没有提供，因此屏幕显示 `확인일 미상`（核实日期未知）。

如果 Python 支持 Tk，且当前环境有图形界面，可用以下命令打开桌面模拟器。

```sh
python -B -m glasses
```

界面使用韩语。粘贴公开的 HTTPS 页面网址，点击 **읽기**（读取）。使用 **이전**（上一个）和 **다음**（下一个）切换来源，点击 **복사**（复制）即可复制页面或来源的完整网址。在终端中，请将 `python -B -m glasses "PAGE_URL"` 中的 `PAGE_URL` 替换为实际页面网址。

## 网站如何发布简报

“AI 上下文简报”是暂用名称。[v1 阅读器](../glasses/brief.py)采用实验性约定，该约定尚未成为公认标准。阅读器在初始 HTML 的 `<head>` 中查找唯一一条明确指向简报的链接。它不会执行 JavaScript，也不会猜测文件路径。

```html
<link rel="canonical" href="https://books.example/visit/hours">
<link id="context-brief" rel="alternate" type="application/json" href="/notes/open.json">
```

在这个虚构网站中，`/notes/open.json` 返回以 UTF-8 编码的 `application/json` 响应。

```json
{
  "version": 1,
  "page_url": "https://books.example/visit/hours",
  "type": "library",
  "title": "月光图书馆",
  "summary": "工作日开放至晚上 9 点。还书箱在正门右侧。",
  "source_url": "https://books.example/guide#hours",
  "checked_on": "2026-12-18"
}
```

`version` 必须是整数 `1`。`page_url` 必须与 HTML 中的规范网址（canonical）一致。若页面未声明规范网址，则以重定向后的最终页面网址为准。`type`、`title` 和 `summary` 必须是非空字符串。网站可以自定义类型。`source_url` 和 `checked_on` 为可选字段。

## 如何解读屏幕信息

- 每个来源都与该条目的核实日期（`YYYY-MM-DD`）一起显示。缺失的值标为未知。如果核实日期在未来、距今超过 30 天或数据仅覆盖部分内容，屏幕会显示提示。客户端不会独立核实内容的真实性。
- `snapshot_date` 表示数据快照的基准日期。项目阶段的核实日期取自 `stage.checked_on`，新闻取自每条消息的 `verified_on`，问答取自各主题的 `checked_on`。
- 找不到简报、版本不受支持、数据无效、页面不匹配、请求被拦截和网络故障各有对应提示。

## 网络限制与测试

[HTTP 客户端](../glasses/transport.py)仅通过 443 端口访问公开的 HTTPS 地址。简报链接和重定向地址必须与页面同源。引用的来源可以位于其他网站，客户端不会自动访问这些网址。每次请求的超时时间为 8 秒，每个资源最多允许 3 次重定向。只接受未经压缩的 UTF-8 响应，HTML 上限为 512 KiB，JSON 上限为 64 KiB。

```sh
python -B -m unittest discover -s tests -v
```

离线测试涵盖[链接发现与验证](../tests/test_brief.py)、[Moatown 的五种简报类型](../tests/test_moatown.py)、[网络限制](../tests/test_transport.py)以及[屏幕布局与交互](../tests/test_display.py)。如果缺少 Tk 或图形显示环境，测试程序会跳过 Tk 测试。

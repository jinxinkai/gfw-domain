# gfw-domain

从 [gfwlist](https://github.com/gfwlist/gfwlist) 自动生成的域名列表与 dnsmasq 配置。

## 制品

| 文件 | 说明 |
| --- | --- |
| `gfwlist-domains.txt` | 纯域名列表，每行一个域名，按字母排序；拦截域名和白名单域名都在里面 |
| `gfwlist.dnsmasq.conf` | dnsmasq 配置：拦截域名用 `address=/域名/127.0.0.1`，白名单域名用 `server=/域名/#` 走正常上游 |

下载地址：

- 仓库文件（始终是最新提交）：`https://raw.githubusercontent.com/jinxinkai/gfw-domain/main/gfwlist-domains.txt`、`https://raw.githubusercontent.com/jinxinkai/gfw-domain/main/gfwlist.dnsmasq.conf`
- 每次 Actions 运行的制品：在 [Actions](../../actions/workflows/update.yml) 页面选择对应运行，在页面底部的 Artifacts 里下载 `gfwlist`

## 更新机制

- GitHub Actions 每 6 小时（上游列表的过期时间）检查一次上游 `list.txt`，也支持在 Actions 页面手动触发。
- 每次运行都会重新生成两个文件并上传制品；如果上游内容有变化，会把新文件自动提交到 `main`，没有变化则不产生提交。
- 上游规则里的正则、标签内通配符、裸 IP 无法用 dnsmasq 规则表达，会被跳过并在工作流日志里列出；目前有 11 条。

## 本地生成

```bash
python scripts/convert.py
```

脚本也接受本地文件作为输入（`python scripts/convert.py path/to/list.txt`），输入同时兼容官方 base64 编码和明文 AutoProxy 格式。

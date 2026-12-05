# mihomo 去广告规则

每日合并 Sukka 基础去广告、ACL4SSR BanAD 和 ACL4SSR BanProgramAD。域名规则和少量关键词、IP 规则分两个文件发布，使用时将它们接到同一个拦截策略组。这样 mihomo 可以用域名匹配器处理大部分请求。

| 订阅 | mihomo 类型 | 内容 |
| --- | --- | --- |
| [domains.txt](https://raw.githubusercontent.com/wuuduf/mihomo-adblock-merged/main/rules/domains.txt) | `domain / text` | 精确域名与域名后缀 |
| [other.list](https://raw.githubusercontent.com/wuuduf/mihomo-adblock-merged/main/rules/other.list) | `classical / text` | 域名关键词及 IPv4、IPv6 网段，保留适用的 `no-resolve` |

## 接入 mihomo

把两个 provider 添加到已有的 `rule-providers`。在 `rules` 中把这两条规则放在自己的放行白名单之后，指向同一策略组。下例沿用「🛑 全球拦截」，请按自己的组名调整。若已单独订阅了这三个上游，接入两份合并产物后即可移除对应的旧引用。

```yaml
rule-providers:
  MergedAdDomains:
    type: http
    behavior: domain
    format: text
    interval: 86400
    path: ./ruleset/MergedAdDomains.txt
    url: https://raw.githubusercontent.com/wuuduf/mihomo-adblock-merged/main/rules/domains.txt
  MergedAdOther:
    type: http
    behavior: classical
    format: text
    interval: 86400
    path: ./ruleset/MergedAdOther.list
    url: https://raw.githubusercontent.com/wuuduf/mihomo-adblock-merged/main/rules/other.list

rules:
  # 在此之前保留已有白名单
  - RULE-SET,MergedAdDomains,🛑 全球拦截
  - RULE-SET,MergedAdOther,🛑 全球拦截
```

## 更新

GitHub Actions 计划每天北京时间 07:23（UTC 23:23）检查上游。GitHub 可能延后启动定时任务。有变更时工作流提交两个文件，提交历史记录每次发布的差异。客户端通过示例中的 `interval: 86400` 每 24 小时检查一次。也可以在 [Actions](https://github.com/wuuduf/mihomo-adblock-merged/actions) 手动运行，在本地仓库根目录运行 `python3 build.py` 可生成相同格式的文件。

## 数据来源与许可

- Sukka 基础去广告域名来自 Sukka 维护的发布仓库，保留其 AGPL-3.0 许可和上游署名。[基础清单](https://raw.githubusercontent.com/SukkaLab/ruleset.skk.moe/master/Clash/domainset/reject.txt) · [项目与数据来源](https://github.com/SukkaW/Surge) · [许可全文](licenses/AGPL-3.0.txt)
- BanAD 与 BanProgramAD 来自 ACL4SSR，沿用 CC BY-SA 4.0。这里对原规则作了格式整理、合并和去重。[BanAD](https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/Clash/BanAD.list) · [BanProgramAD](https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/Clash/BanProgramAD.list) · [许可全文](licenses/CC-BY-SA-4.0.txt)

# AstrBot CAS 查询插件

一个用于 AstrBot (v3) 的化学物质查询插件。输入 CAS 号自动获取化合物名称、分子式、分子量等信息。

## 功能
- 自动识别消息中的 CAS 号并返回详情。
- 支持 `/cas [CAS号]` 手动查询。
- 数据来源：PubChem API。

## 安装方法
在 AstrBot 管理面板的插件市场中，点击“通过链接安装”，输入此仓库地址：
`https://github.com/MasaIodine/astrbot_plugin_cas_query`

## 依赖
- aiohttp (插件加载时会自动安装)
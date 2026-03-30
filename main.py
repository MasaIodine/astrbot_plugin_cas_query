import aiohttp
import re
from astrbot.api.event import filter, AstrMessageEvent, MessageEventResult
from astrbot.api.star import Context, Star, register
from astrbot.api import logger

@register("cas_query", "MasaIodine", "查询 CAS 化学物质信息", "1.0.0")
class CASQueryPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)

    # 使用 command 装饰器，直接获取用户输入的参数
    @filter.command("cas")
    async def on_cas_command(self, event: AstrMessageEvent, cas_nr: str = None):
        if not cas_nr:
            yield event.plain_result("❌ 请输入 CAS 号，例如：/cas 64-17-5")
            return

        # 简单的格式校验
        if not re.match(r'^\d{1,7}-\d{2}-\d$', cas_nr):
            yield event.plain_result("❌ CAS 格式不正确，应为：数字-数字-数字")
            return

        # 调用 API
        result = await self.fetch_chemical_info(cas_nr)
        
        if result:
            msg = (
                f"🧪 化学物质信息\n"
                f"━━━━━━━━━━━━━━\n"
                f"🔹 CAS 号: {cas_nr}\n"
                f"🔹 名称: {result.get('name', '未知')}\n"
                f"🔹 分子式: {result.get('formula', '未知')}\n"
                f"🔹 分子量: {result.get('mw', '未知')} g/mol\n"
                f"🔹 IUPAC名称: {result.get('iupac', '未知')}\n"
                f"🔗 https://pubchem.ncbi.nlm.nih.gov/compound/{result.get('cid')}"
            )
            yield event.plain_result(msg)
        else:
            yield event.plain_result(f"❌ 未能从 PubChem 查找到 CAS {cas_nr} 的信息。")

    async def fetch_chemical_info(self, cas: str):
        """异步请求 PubChem API"""
        cid_url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{cas}/cids/JSON"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(cid_url, timeout=10) as resp:
                    if resp.status != 200: return None
                    data = await resp.json()
                    cid = data['IdentifierList']['CID'][0]

                prop_url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/property/MolecularFormula,MolecularWeight,IUPACName,Title/JSON"
                async with session.get(prop_url, timeout=10) as resp:
                    if resp.status != 200: return None
                    prop_data = await resp.json()
                    props = prop_data['PropertyTable']['Properties'][0]
                    return {
                        "cid": cid,
                        "name": props.get('Title'),
                        "formula": props.get('MolecularFormula'),
                        "mw": props.get('MolecularWeight'),
                        "iupac": props.get('IUPACName')
                    }
        except:
            return None
import aiohttp
import re
import asyncio
from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger

@register("cas_query", "YourName", "专业级 CAS 化学物质信息查询插件", "1.2.0")
class CASQueryPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        self._session: aiohttp.ClientSession = None

    def _get_session(self) -> aiohttp.ClientSession:
        """复用 aiohttp 会话，减少开销"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        return self._session

    def validate_cas(self, cas: str) -> bool:
        """验证 CAS 号的校验位是否有效"""
        try:
            # 格式：数字-数字-校验位
            parts = cas.split('-')
            if len(parts) != 3: return False
            
            # 去掉连字符，取最后一位作为校验码
            check_digit = int(parts[2])
            main_part = (parts[0] + parts[1])[::-1] # 反转前两部分数字
            
            # 算法：从个位开始，每一位乘以其位置权重(1,2,3...)，求和后对10取余
            checksum = sum(int(digit) * (i + 1) for i, digit in enumerate(main_part))
            return (checksum % 10) == check_digit
        except (ValueError, IndexError):
            return False

    @filter.command("cas")
    async def on_cas_command(self, event: AstrMessageEvent, cas_nr: str = None):
        if not cas_nr:
            yield event.plain_result("💡 请输入 CAS 号，例如: /cas 64-17-5")
            return
        
        # 1. 使用 fullmatch 进行严格正则检查
        if not re.fullmatch(r'\d{1,7}-\d{2}-\d', cas_nr):
            yield event.plain_result("❌ 格式错误：CAS 应为 '数字-数字-数字'。")
            return

        # 2. 校验位验证（逻辑严密性）
        if not self.validate_cas(cas_nr):
            yield event.plain_result(f"❌ 无效的 CAS 号：校验位匹配失败。")
            return

        # 3. 执行查询
        result = await self.fetch_chemical_info(cas_nr)
        if result:
            yield event.plain_result(self.format_msg(cas_nr, result))
        else:
            yield event.plain_result(f"🔍 未能在数据库中找到 CAS {cas_nr} 的有效信息。")

    @filter.regex(r'\b(\d{1,7}-\d{2}-\d)\b')
    async def on_cas_match(self, event: AstrMessageEvent, match=None):
        """自动识别模式"""
        # 1. 安全检查：如果 match 为空（框架异常）或消息看起来是个指令，则不触发
        if not match:
            return
            
        # 如果用户是在用 /cas 指令，正则逻辑就不再重复执行，避免回复两次
        # 检查消息原文是否以常见的指令前缀开头
        raw_msg = event.message_str.strip()
        if raw_msg.startswith(('/', '!', '！', '。')):
            return
            
        cas_nr = match.group(1)
        
        # 2. 校验位验证
        if self.validate_cas(cas_nr):
            result = await self.fetch_chemical_info(cas_nr)
            if result:
                yield event.plain_result(self.format_msg(cas_nr, result))

    async def fetch_chemical_info(self, cas: str):
        """异步请求 PubChem API，包含严谨的异常处理"""
        session = self._get_session()
        cid_url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{cas}/cids/JSON"
        
        try:
            async with session.get(cid_url) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                
                # 安全获取 CID 列表
                cids = data.get('IdentifierList', {}).get('CID', [])
                if not cids:
                    return None
                cid = cids[0]

            prop_url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/property/MolecularFormula,MolecularWeight,IUPACName,Title/JSON"
            async with session.get(prop_url) as resp:
                if resp.status != 200:
                    return None
                prop_data = await resp.json()
                
                # 安全获取属性列表
                props_list = prop_data.get('PropertyTable', {}).get('Properties', [])
                if not props_list:
                    return None
                props = props_list[0]
                
                return {
                    "cid": cid,
                    "name": props.get('Title'),
                    "formula": props.get('MolecularFormula'),
                    "mw": props.get('MolecularWeight'),
                    "iupac": props.get('IUPACName')
                }
        except aiohttp.ClientError as e:
            logger.error(f"[CAS查询] 网络请求异常: {e}")
        except asyncio.TimeoutError:
            logger.error(f"[CAS查询] 请求超时")
        except Exception as e:
            logger.error(f"[CAS查询] 未知错误: {e}", exc_info=True)
        return None

    def format_msg(self, cas: str, result: dict) -> str:
        """格式化输出，处理字段缺失情况"""
        name = result.get('name') or "未知"
        formula = result.get('formula') or "未知"
        mw = result.get('mw')
        mw_str = f"{mw} g/mol" if mw else "未知"
        iupac = result.get('iupac') or "未知"
        
        return (
            f"🧪 化学物质信息\n"
            f"━━━━━━━━━━━━━━\n"
            f"🔹 CAS 号: {cas}\n"
            f"🔹 名称: {name}\n"
            f"🔹 分子式: {formula}\n"
            f"🔹 分子量: {mw_str}\n"
            f"🔹 IUPAC名称: {iupac}\n"
            f"🔗 https://pubchem.ncbi.nlm.nih.gov/compound/{result['cid']}"
        )

    def __del__(self):
        """插件销毁时尝试关闭 session"""
        if self._session and not self._session.closed:
            asyncio.create_task(self._session.close())
"""MCP sunucusunu gerçek protokolle (stdio) başlatıp araçları çağırır. Anahtar .env'den okunur.

    python scripts/mcp_dene.py
"""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = Path(__file__).resolve().parent.parent
CALLS = [
    ("yillik_enflasyon", {"ay": "son"}),
    ("enflasyon_duzelt", {"tutar": 1000, "baslangic": "2020-01"}),
    ("dolar_mi_tl_mi", {"tutar": 100000, "baslangic": "2024-01-02"}),
    ("enflasyon_duzelt", {"tutar": 1000, "baslangic": "2030-01"}),     # hata beklenir: gelecek
]


async def main():
    params = StdioServerParameters(command=sys.executable, args=["-m", "evds_hesap.mcp_server"], cwd=str(ROOT))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            print("Araçlar:", ", ".join(t.name for t in (await s.list_tools()).tools), "\n")
            for name, args in CALLS:
                res = await s.call_tool(name, args)
                data = json.loads(res.content[0].text)
                print(f"{name}({args})")
                print("  ", data.get("aciklama") or data.get("hata"))
                for n in data.get("notlar", []):
                    print("   not:", n)
                print()


if __name__ == "__main__":
    asyncio.run(main())

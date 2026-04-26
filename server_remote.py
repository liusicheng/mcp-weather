"""
天气查询 MCP Server —— Streamable HTTP 版本

与 server.py 的区别：
1. 增加 stateless_http=True，支持多实例水平扩展
2. 启动方式从 stdio 改为 streamable-http
"""

from mcp.server.fastmcp import FastMCP
import httpx

# ================================================================
# 创建 Server 实例（注意两个新增参数）
# ================================================================
# stateless_http=True  每个请求独立处理，不依赖内存中的 session。
#                      如果不开启，多实例部署时会因 session 丢失而报错。
# json_response=True   返回结构化 JSON 格式。
mcp = FastMCP(
    "weather-server",
    stateless_http=True,
    json_response=True,
)


# ================================================================
# 工具定义（与 server.py 完全相同）
# ================================================================

@mcp.tool()
async def get_weather(city: str) -> dict:
    """获取指定城市的当前天气信息。

    参数：
        city: 城市名称（英文），如 Beijing、Tokyo、London
    """
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"https://wttr.in/{city}?format=j1",
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            current = data["current_condition"][0]

            return {
                "city": city,
                "temperature_celsius": current["temp_C"],
                "humidity_percent": current["humidity"],
                "feels_like_celsius": current["FeelsLikeC"],
                "description": current["weatherDesc"][0]["value"],
                "wind_speed_kmh": current["windspeedKmph"],
            }
    except httpx.TimeoutException:
        return {"error": f"查询 {city} 超时，请稍后重试"}
    except Exception as e:
        return {"error": f"查询失败: {str(e)}"}


@mcp.tool()
async def get_forecast(city: str, days: int = 3) -> list:
    """获取指定城市未来几天的天气预报。

    参数：
        city: 城市名称（英文）
        days: 预报天数，默认 3 天，最多 3 天
    """
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"https://wttr.in/{city}?format=j1",
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()

            forecasts = []
            for day in data.get("weather", [])[:days]:
                forecasts.append({
                    "date": day["date"],
                    "max_temp_c": day["maxtempC"],
                    "min_temp_c": day["mintempC"],
                    "description": day["hourly"][4]["weatherDesc"][0]["value"],
                })
            return forecasts
    except Exception as e:
        return [{"error": str(e)}]


@mcp.tool()
def temperature_convert(value: float, from_unit: str) -> dict:
    """摄氏度与华氏度互相转换。

    参数：
        value: 温度数值
        from_unit: 原始单位，C 表示摄氏度，F 表示华氏度
    """
    if from_unit.upper() == "C":
        result = value * 9 / 5 + 32
        return {"input": f"{value}°C", "output": f"{result:.1f}°F"}
    elif from_unit.upper() == "F":
        result = (value - 32) * 5 / 9
        return {"input": f"{value}°F", "output": f"{result:.1f}°C"}
    else:
        return {"error": "from_unit 必须是 C 或 F"}


@mcp.resource("weather://cities")
def list_cities() -> str:
    """返回支持查询天气的热门城市列表"""
    cities = [
        "Beijing", "Shanghai", "Tokyo", "London",
        "New York", "Paris", "Sydney", "Singapore",
    ]
    return "\n".join(cities)


# ================================================================
# 以 Streamable HTTP 模式启动
# ================================================================
# 启动后，MCP 端点为 http://0.0.0.0:8000/mcp
# 其中 /mcp 是默认路径，可通过 mount_path 参数修改。

if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=8000,
    )
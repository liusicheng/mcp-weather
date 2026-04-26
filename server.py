"""
天气查询 MCP Server

提供天气查询、天气预报、温度转换三个工具，
以及一个城市列表资源和一个旅行建议提示词模板。
"""

from mcp.server.fastmcp import FastMCP

# ================================================================
# 第 1 步：创建 Server 实例
# ================================================================
# name ——  服务名称，会显示在客户端界面
# json_response —— 返回结构化 JSON，推荐开启
mcp = FastMCP("weather-server", json_response=True)


# ================================================================
# 第 2 步：注册工具（Tool）
# ================================================================
# @mcp.tool() 装饰器将普通函数注册为 MCP 工具。
# 模型根据函数的 docstring 判断何时调用该工具，
# 根据参数的类型标注生成输入 schema。
# 因此，docstring 和类型标注的质量直接影响模型的调用准确率。

@mcp.tool()
async def get_weather(city: str) -> dict:
    """获取指定城市的当前天气信息。

    参数：
        city: 城市名称（英文），如 Beijing、Tokyo、London
    """
    import httpx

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
    import httpx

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
                    "avg_temp_c": day["avgtempC"],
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


# ================================================================
# 第 3 步：注册资源（Resource）—— 只读数据，无副作用
# ================================================================

@mcp.resource("weather://cities")
def list_cities() -> str:
    """返回支持查询天气的热门城市列表"""
    cities = [
        "Beijing", "Shanghai", "Guangzhou", "Shenzhen",
        "Tokyo", "Seoul", "London", "Paris",
        "New York", "San Francisco", "Sydney", "Singapore",
    ]
    return "\n".join(cities)


# ================================================================
# 第 4 步：注册提示词模板（Prompt）
# ================================================================

@mcp.prompt()
def travel_advisor(destination: str, date: str) -> str:
    """生成旅行天气咨询的提示词"""
    return (
        f"我计划在 {date} 前往 {destination} 旅行。\n"
        f"请帮我：\n"
        f"1. 查询当地天气\n"
        f"2. 查询未来 3 天的天气预报\n"
        f"3. 给出穿衣建议\n"
        f"4. 提醒需要注意的天气状况"
    )


# ================================================================
# 第 5 步：启动入口
# ================================================================
# 默认使用 stdio 传输，适配 Claude Desktop 本地模式。
# 远程部署请参见第七章的 server_http.py。

if __name__ == "__main__":
    mcp.run(transport="stdio")
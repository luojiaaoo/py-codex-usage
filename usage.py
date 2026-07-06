import requests
import json
from pathlib import Path
from datetime import datetime
import os


def get_codex_credentials():
    """
    从常见的认证文件路径读取 Codex 凭证
    """
    home = Path.home()

    # 尝试读取环境变量
    codex_home = os.environ.get("CODEX_HOME")
    if codex_home:
        auth_path = Path(codex_home) / "auth.json"
        if auth_path.exists():
            return auth_path

    # 常见的认证文件路径
    possible_paths = [home / ".config" / "codex" / "auth.json", home / ".codex" / "auth.json"]

    for path in possible_paths:
        if path.exists():
            return path

    return None


def load_codex_auth(auth_path):
    """
    加载 Codex 认证信息
    """
    with open(auth_path, "r") as f:
        auth_data = json.load(f)

    tokens = auth_data.get("tokens", {})

    access_token = tokens.get("access_token")
    refresh_token = tokens.get("refresh_token")
    account_id = tokens.get("account_id")

    if not access_token:
        raise ValueError("No access token found in auth.json")

    return {"access_token": access_token, "refresh_token": refresh_token, "account_id": account_id}


def refresh_codex_token(refresh_token):
    """
    刷新 Codex 访问令牌
    """
    url = "https://auth.openai.com/oauth/token"

    # 使用与 Swift 代码相同的 client_id
    client_id = "app_EMoamEEZ73f0CkXaXp7hrann"

    data = {"grant_type": "refresh_token", "client_id": client_id, "refresh_token": refresh_token}

    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    response = requests.post(url, data=data, headers=headers, timeout=15)
    response.raise_for_status()

    return response.json()


def fetch_codex_usage(accessToken, accountID=None):
    """
    获取 Codex 剩余量信息
    """
    url = "https://chatgpt.com/backend-api/wham/usage"

    headers = {
        "Authorization": f"Bearer {accessToken}",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Content-Type": "application/json",
    }

    if accountID:
        headers["ChatGPT-Account-Id"] = accountID

    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()

    return response.json()


def format_percentage(value):
    """格式化百分比显示"""
    if value is None:
        return "n/a"
    return f"{value:.0f}%"


def format_datetime(timestamp):
    """格式化时间戳为可读日期时间"""
    if timestamp is None:
        return "n/a"

    # 时间戳是 Unix 时间（秒）
    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime("%Y年%m月%d日 %H:%M")


def format_countdown(timestamp):
    """计算并格式化倒计时"""
    if timestamp is None:
        return "n/a"

    dt = datetime.fromtimestamp(timestamp)
    now = datetime.now()
    delta = dt - now

    if delta.total_seconds() < 0:
        return "expired"

    days = delta.days
    hours, remainder = divmod(delta.seconds, 3600)
    minutes, _ = divmod(remainder, 60)

    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    elif hours > 0:
        return f"{hours}h {minutes}m"
    else:
        return f"{minutes}m"


def main():
    try:
        # 1. 获取凭证
        print("🔍 寻找 Codex 认证文件...")
        auth_path = get_codex_credentials()

        if not auth_path:
            print("❌ 未找到 Codex 认证文件")
            print("请确保以下位置之一存在 auth.json 文件：")
            print("- $CODEX_HOME/auth.json")
            print("- ~/.config/codex/auth.json")
            print("- ~/.codex/auth.json")
            return

        print(f"✅ 找到认证文件: {auth_path}")

        # 2. 加载凭证
        credentials = load_codex_auth(auth_path)
        access_token = credentials["access_token"]
        account_id = credentials.get("account_id")

        # 3. 尝试获取剩余量
        print("📊 正在获取剩余量信息...")
        usage_data = fetch_codex_usage(access_token, account_id)

        # 4. 解析并显示数据
        plan_type = usage_data.get("plan_type")
        rate_limit = usage_data.get("rate_limit", {})

        primary_window = rate_limit.get("primary_window", {})
        secondary_window = rate_limit.get("secondary_window", {})

        # 提取剩余量百分比（100 - 已用百分比）
        five_hour_used = primary_window.get("used_percent")
        week_used = secondary_window.get("used_percent")
        five_hour_percent = 100 - five_hour_used if five_hour_used is not None else None
        week_percent = 100 - week_used if week_used is not None else None

        # 提取重置时间（Unix 时间戳）
        five_hour_reset = primary_window.get("reset_at")
        week_reset = secondary_window.get("reset_at")

        # 5. 格式化输出
        print("\n" + "=" * 50)
        print("🚀 Codex 剩余量报告")
        print("=" * 50)
        print(f"计划类型: {plan_type or '未知'}")
        print("-" * 50)

        print(f"⏰ 5小时剩余量: {format_percentage(five_hour_percent)}")
        if five_hour_reset:
            reset_time = format_datetime(five_hour_reset)
            countdown = format_countdown(five_hour_reset)
            print(f"   重置时间: {reset_time} ({countdown})")

        print(f"\n📅 周剩余量: {format_percentage(week_percent)}")
        if week_reset:
            reset_time = format_datetime(week_reset)
            countdown = format_countdown(week_reset)
            print(f"   重置时间: {reset_time} ({countdown})")

        print("-" * 50)
        print(f"更新时间: {datetime.now().strftime('%Y年%m月%d日 %H:%M')}")
        print("=" * 50)

        # 整理成json格式
        json_data = {
            "plan_type": plan_type,
            "five_hour_percent": five_hour_percent,
            "week_percent": week_percent,
            "five_hour_reset": five_hour_reset,
            "week_reset": week_reset,
        }
        print(json.dumps(json_data, ensure_ascii=False, indent=4))

    except requests.exceptions.RequestException as e:
        print(f"❌ 网络请求错误: {e}")
    except json.JSONDecodeError as e:
        print(f"❌ JSON 解析错误: {e}")
    except Exception as e:
        print(f"❌ 发生错误: {e}")


if __name__ == "__main__":
    main()

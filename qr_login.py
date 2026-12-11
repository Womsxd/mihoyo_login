import json
import time
import httpx
import random
import argparse
from string import ascii_letters, digits
from qrcode.main import QRCode
from qrcode.image.styledpil import StyledPilImage
from typing import Optional, Tuple, TypedDict, Literal
from io import StringIO
import logging
import uuid
import hashlib
from copy import deepcopy

# 米游社 App 的版本，必须和 Salt 配套
APP_VERSION = "2.117.0"
# passport 换票用的版本与 Salt
PASSPORT_VERSION = "2.44.0"
SALT_PASSPORT = "JwYDpKvLj6MrMqqYU6jTKF17KNO2PXoS"
# 米游社 App 的 app_id 与客户端类型（2 为安卓）
MIYOUSHE_APP_ID = "bll8iq97cem8"
MIYOUSHE_CLIENT_TYPE = "2"
DEVICE_NAME = "Xiaomi MI 6"
DEVICE_MODEL = "MI 6"
DEVICE_SYS_VERSION = "12"
SALT_6X = "t0qEgfub6cvueAPgR5m9aQWWVciEer7v"

HEADERS_QRCODE_API = {
    "x-rpc-app_version": APP_VERSION,
    "DS": None,
    "x-rpc-aigis": "",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "x-rpc-game_biz": "bbs_cn",
    "x-rpc-sys_version": "12",
    "x-rpc-device_id": uuid.uuid4().hex,
    "x-rpc-device_name": DEVICE_NAME,
    "x-rpc-device_model": DEVICE_MODEL,
    "x-rpc-app_id": "bll8iq97cem8",
    "x-rpc-client_type": "4",
    "User-Agent": "okhttp/4.9.3",
}

TOKEN_BY_GAME_TOKEN_URL = (
    "https://api-takumi.mihoyo.com/account/ma-cn-session/app/getTokenByGameToken"
)
CHECK_QR_URL = "https://hk4e-sdk.mihoyo.com/hk4e_cn/combo/panda/qrcode/query"
QR_URL = "https://hk4e-sdk.mihoyo.com/hk4e_cn/combo/panda/qrcode/fetch"

# 米游社 App 扫码（passport），不会经过 hk4e 的游戏二维码接口
APP_QR_CREATE_URL = "https://passport-api.mihoyo.com/account/ma-cn-passport/app/createQRLogin"
APP_QR_QUERY_URL = "https://passport-api.mihoyo.com/account/ma-cn-passport/app/queryQRLoginStatus"
# 用 SToken 换 LToken / CookieToken（V2 换票）
EXCHANGE_URL = "https://passport-api.mihoyo.com/account/ma-cn-session/app/exchange"
# 向服务器申请 device_fp
DEVICE_FP_URL = "https://public-data-api.mihoyo.com/device-fp/api/getFp"

log = logging
log.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    datefmt='%Y-%m-%dT%H:%M:%S')


class PayloadRaw(TypedDict):
    uid: str
    """用户ID"""
    token: str
    """游戏Token"""


class PayLoad(TypedDict):
    proto: Literal["Account", "Raw"]
    raw: PayloadRaw
    ext: str


class CheckQRResult(TypedDict):
    stat: str
    """状态"""
    payload: PayLoad
    realname_info: dict


class StokenDataTokenResult(TypedDict):
    token_type: int
    """SToken类型"""
    token: str
    """SToken"""


class StokenDataUserInfoResult(TypedDict):
    aid: str
    """用户ID"""
    mid: str
    """用户代号"""


class StokenDataResult(TypedDict):
    token: StokenDataTokenResult
    user_info: StokenDataUserInfoResult
    realname_info: dict
    need_realperson: bool


class StokenResult(TypedDict):
    retcode: int
    message: str
    data: StokenDataResult


def get_ds2(query: str = "", body: str = "") -> str:
    """
    获取米游社的签名字符串，用于访问米游社API时的签名验证。

    :param query: 请求的查询参数
    :param body: 请求的主体内容
    :return: 返回一个字符串，格式为"时间戳,随机字符串,签名"。
    """
    n = SALT_6X
    i = str(int(time.time()))
    r = str(random.randint(100001, 200000))
    c = hashlib.md5(f'salt={n}&t={i}&r={r}&b={body}&q={query}'.encode()).hexdigest()
    return f"{i},{r},{c}"


def get_ds_passport(body: str) -> str:
    """
    获取 passport 接口的签名字符串（换票用，Salt 与米游社接口不同）。

    :param body: 请求的主体内容
    :return: 返回一个字符串，格式为"时间戳,随机字符串,签名"。
    """
    i = str(int(time.time()))
    r = ''.join(random.sample(ascii_letters.lower() + digits, 6))
    c = hashlib.md5(f'salt={SALT_PASSPORT}&t={i}&r={r}&b={body}&q='.encode()).hexdigest()
    return f"{i},{r},{c}"


def get_qr_url() -> Tuple[str, str, str, str]:
    """
    说明:
        获取二维码URL
    """
    app_id = "1"
    device = "".join(random.choices((ascii_letters + digits), k=64))
    _json = {
        "app_id": app_id,
        "device": device,
    }
    response = httpx.post(QR_URL, json=_json)
    result = response.json()
    data = result["data"]
    qr_url: str = data["url"]
    ticket = qr_url.split("ticket=")[1]
    return qr_url, app_id, ticket, device


def check_login(app_id: str, ticket: str, device: str):
    """
    说明:
        检查二维码登录状态
    参数:
        :param app_id: 来自`get_qr_url`的`_json`
        :param ticket: 来自`get_qr_url`
        :param device: 设备ID
    """
    # {'stat': 'Init', 'payload': {'proto': 'Raw', 'raw': '', 'ext': ''}, 'realname_info': None}
    # {'stat': 'Scanned', 'payload': {'proto': 'Raw', 'raw': '', 'ext': ''}, 'realname_info': None}
    # {'stat': 'Confirmed', 'payload': {'proto': 'Account', 'raw': '{"uid":"","token":""}', 'ext': ''}, 'realname_info': None}
    while True:
        _json = {"app_id": app_id, "ticket": ticket, "device": device}
        response = httpx.post(CHECK_QR_URL, json=_json)
        result = response.json()
        data: CheckQRResult = result["data"]
        # match python>=3.10
        if data["stat"] == "Init":
            log.info("等待扫码")
        elif data["stat"] == "Scanned":
            log.info("等待确认")
        elif data["stat"] == "Confirmed":
            log.info("登录成功")
            raw = json.loads(data["payload"]["raw"])
            game_token = raw["token"]
            uid = raw["uid"]
            return uid, game_token
        else:
            log.error("未知的状态")
            raise ValueError("未知的状态")
        time.sleep(1)


def show_qrcode(qr_url: str, path: str = "code.png"):
    """
    说明:
        显示二维码
    参数:
        :param qr_url: 二维码URL
        :param path: 二维码图片保存路径
    """
    qr = QRCode()
    qr.add_data(qr_url)
    image = qr.make_image()
    image.save(path)
    f = StringIO()
    qr.print_ascii(out=f)
    f.seek(0)
    print(f.read())
    log.info(f"二维码已保存到 {path}")


def get_stoken_by_game_token(uid: str, game_token: str):
    """
    说明:
        获取stoken
    参数:
        :param uid: 用户ID
        :param game_token: 游戏Token
    """
    headers = deepcopy(HEADERS_QRCODE_API)
    _json = {"account_id": int(uid), "game_token": game_token}
    headers["DS"] = get_ds2(body=json.dumps(_json))
    response = httpx.post(
        TOKEN_BY_GAME_TOKEN_URL,
        headers=headers,
        json=_json,
    )
    result: StokenResult = response.json()
    data = result["data"]
    mid = data["user_info"]["mid"]
    return mid, data["token"]["token"]


def request_device_fp(device: dict) -> str:
    """
    说明:
        向服务器申请一枚 device_fp
        签到等接口会校验设备指纹，随机串不被接受，这里直接走官方接口现申请；
        申请失败不影响登录，只是后续请求不带这个头。
    参数:
        :param device: 设备信息（id / name / model）
    返回:
        13 位 device_fp，失败时返回空字符串
    """
    device_id = device["id"]
    payload = {
        # getFp 的 device_id 是 16 位十六进制（Android ID 形态），由设备 ID 稳定推出
        "device_id": uuid.uuid5(uuid.NAMESPACE_URL, f"android_id:{device_id}").hex[:16],
        "seed_id": str(uuid.uuid4()),
        "seed_time": str(int(time.time() * 1000)),
        # platform：2 为 Android；app_name 对应国服米游社
        "platform": "2",
        "device_fp": "".join(random.choice("0123456789abcdef") for _ in range(13)),
        "app_name": "bbs_cn",
        "ext_fields": json.dumps(
            {
                "oaid": str(uuid.uuid5(uuid.NAMESPACE_URL, f"oaid:{device_id}")),
                "board": "msm8998",
                "brand": "Xiaomi",
                "manufacturer": "Xiaomi",
                "model": device["model"],
                "osVersion": DEVICE_SYS_VERSION,
                "sdkVersion": "31",
                "packageName": "com.mihoyo.hyperion",
                "packageVersion": APP_VERSION,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "bbs_device_id": device_id,
    }
    try:
        response = httpx.post(
            DEVICE_FP_URL,
            json=payload,
            headers={"User-Agent": "okhttp/4.9.3"},
            timeout=20,
        )
        result = response.json()
    except Exception as exc:
        log.warning(f"申请 device_fp 失败（{type(exc).__name__}），本次不带设备指纹")
        return ""
    data = result.get("data") or {}
    fp = data.get("device_fp") or ""
    if result.get("retcode") != 0 or str(data.get("code")) != "200" or len(fp) != 13:
        log.warning(f"申请 device_fp 未通过校验（{data.get('msg') or result.get('message')}），本次不带设备指纹")
        return ""
    log.info("device_fp 申请成功")
    return fp


def build_app_headers(device: dict, body: str) -> dict:
    """
    说明:
        米游社 App 接口的请求头
    参数:
        :param device: 设备信息
        :param body: 请求体，用于计算 DS
    """
    headers = {
        "x-rpc-app_id": MIYOUSHE_APP_ID,
        "x-rpc-client_type": MIYOUSHE_CLIENT_TYPE,
        "x-rpc-app_version": APP_VERSION,
        "x-rpc-sys_version": DEVICE_SYS_VERSION,
        "x-rpc-game_biz": "bbs_cn",
        "x-rpc-device_id": device["id"],
        "x-rpc-device_name": device["name"],
        "x-rpc-device_model": device["model"],
        "x-rpc-channel": "miyousheluodi",
        "DS": get_ds2(body=body),
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "okhttp/4.9.3",
    }
    if device.get("fp"):
        headers["x-rpc-device_fp"] = device["fp"]
    return headers


def create_app_qr(device: dict) -> Tuple[str, str]:
    """
    说明:
        创建米游社 App 扫码登录会话
    参数:
        :param device: 设备信息
    返回:
        (二维码内容, ticket)
    """
    body = "{}"
    response = httpx.post(
        APP_QR_CREATE_URL,
        content=body.encode(),
        headers=build_app_headers(device, body),
        timeout=25,
    )
    result = response.json()
    if result.get("retcode") != 0:
        raise RuntimeError(f"创建二维码失败：retcode={result.get('retcode')}，message={result.get('message')}")
    data = result.get("data") or {}
    qr_url = data.get("url")
    ticket = data.get("ticket")
    if not qr_url or not ticket:
        raise RuntimeError("创建二维码失败：响应缺少 url 或 ticket")
    return qr_url, ticket


def check_app_qr(device: dict, ticket: str) -> dict:
    """
    说明:
        查询米游社 App 扫码状态
    参数:
        :param device: 设备信息
        :param ticket: 创建二维码时拿到的 ticket
    """
    body = json.dumps({"ticket": ticket}, separators=(",", ":"))
    response = httpx.post(
        APP_QR_QUERY_URL,
        content=body.encode(),
        headers=build_app_headers(device, body),
        timeout=20,
    )
    result = response.json()
    if result.get("retcode") != 0:
        raise RuntimeError(f"查询扫码状态失败：retcode={result.get('retcode')}，message={result.get('message')}")
    return result.get("data") or {}


def login_by_app(device: dict, qr_path: str = "code.png") -> Tuple[str, str, str]:
    """
    说明:
        米游社 App 扫码登录，拿到 SToken
        这条链路不走 hk4e 的游戏二维码接口，不会出现 -3503 的风控报错。
    参数:
        :param device: 设备信息
        :param qr_path: 二维码图片保存路径
    返回:
        (stoken, 用户ID, mid)
    """
    qr_url, ticket = create_app_qr(device)
    show_qrcode(qr_url, qr_path)

    last_status = None
    while True:
        data = check_app_qr(device, ticket)
        status = data.get("status")
        if status != last_status:
            log.info(f"扫码状态：{status}")
            last_status = status

        if status == "Confirmed":
            tokens = data.get("tokens") or []
            user_info = data.get("user_info") or {}
            token_item = next((x for x in tokens if x.get("token_type") == 1), None)
            if token_item is None and tokens:
                token_item = tokens[0]
            stoken = (token_item or {}).get("token")
            account_id = user_info.get("aid") or user_info.get("uid") or user_info.get("account_id")
            mid = user_info.get("mid")
            if not all([stoken, account_id, mid]):
                raise RuntimeError("扫码已确认，但响应里缺少 stoken / 账号 / mid")
            return stoken, account_id, mid

        if status in ("Expired", "Canceled", "Cancel"):
            raise RuntimeError(f"二维码已失效（{status}），请重新运行")
        if status not in ("Created", "Init", "Scanned"):
            raise RuntimeError(f"未知的扫码状态：{status}")

        time.sleep(2)


def exchange_token(device: dict, stoken: str, mid: str, target: int) -> str:
    """
    说明:
        用 SToken 换票
    参数:
        :param device: 设备信息
        :param stoken: SToken
        :param mid: 用户 mid，V2 换票必填
        :param target: 2 为 LToken，4 为 CookieToken
    """
    body = json.dumps(
        {
            "dst_token_type": target,
            "src_token": {"token": stoken, "token_type": 1},
            "mid": mid,
        },
        separators=(",", ":"),
    )
    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "DS": get_ds_passport(body),
        "x-rpc-app_id": MIYOUSHE_APP_ID,
        "x-rpc-client_type": MIYOUSHE_CLIENT_TYPE,
        "x-rpc-app_version": APP_VERSION,
        "x-rpc-game_biz": "bbs_cn",
        "x-rpc-sys_version": DEVICE_SYS_VERSION,
        "x-rpc-sdk_version": PASSPORT_VERSION,
        "x-rpc-account_version": PASSPORT_VERSION,
        "x-rpc-lifecycle_id": str(uuid.uuid4()),
        "x-rpc-device_id": device["id"],
        "x-rpc-device_name": device["name"],
        "x-rpc-device_model": device["model"],
        "User-Agent": "okhttp/4.9.3",
    }
    if device.get("fp"):
        headers["x-rpc-device_fp"] = device["fp"]

    response = httpx.post(EXCHANGE_URL, content=body.encode(), headers=headers, timeout=25)
    result = response.json()
    if result.get("retcode") != 0:
        raise RuntimeError(f"换票失败：retcode={result.get('retcode')}，message={result.get('message')}")
    token = ((result.get("data") or {}).get("token") or {}).get("token")
    if not token:
        raise RuntimeError("换票失败：响应缺少 token")
    return token


def build_cookie(account_id: str, mid: str, stoken: str,
                 ltoken: Optional[str], cookie_token: Optional[str]) -> str:
    """
    说明:
        拼一份可以直接写进配置的 Cookie
        只放 V2 凭证：ltoken / cookie_token 是换票得到的 ltoken_v2 / cookie_token_v2；
        没有换票时退化成 stuid + stoken + mid（米游社的签到接口也认这种写法）。
    参数:
        :param account_id: 用户ID
        :param mid: 用户 mid
        :param stoken: SToken
        :param ltoken: LToken
        :param cookie_token: CookieToken
    """
    items = []
    if ltoken and cookie_token:
        items.extend([
            f"ltoken_v2={ltoken}",
            f"ltuid_v2={account_id}",
            f"ltmid_v2={mid}",
            f"cookie_token_v2={cookie_token}",
            f"account_id_v2={account_id}",
            f"account_mid_v2={mid}",
        ])
    items.extend([f"stoken={stoken}", f"stuid={account_id}", f"mid={mid}"])
    return ";".join(items) + ";"


def print_result(account_id: str, mid: str, stoken: str, ltoken: Optional[str],
                 cookie_token: Optional[str], device: dict, as_json: bool) -> None:
    """
    说明:
        输出结果：默认打印可以直接贴进 config.yaml 的字段，`--json` 时输出 JSON
    """
    cookie = build_cookie(account_id, mid, stoken, ltoken, cookie_token)

    if as_json:
        print(json.dumps({
            "stoken": stoken,
            "stuid": account_id,
            "mid": mid,
            "ltoken_v2": ltoken,
            "cookie_token_v2": cookie_token,
            "cookie": cookie,
            "device": device,
        }, ensure_ascii=False, indent=2))
        return

    print("")
    print("========== 复制到 config.yaml ==========")
    print("account:")
    print(f"  cookie: \"{cookie}\"")
    print(f"  stuid: \"{account_id}\"")
    print(f"  stoken: \"{stoken}\"")
    print(f"  mid: \"{mid}\"")
    print("")
    print("device:")
    print(f"  name: \"{device['name']}\"")
    print(f"  model: \"{device['model']}\"")
    print(f"  id: \"{device['id']}\"")
    print(f"  fp: \"{device.get('fp', '')}\"")
    print("========================================")
    print("")
    print("提示：设备 ID 建议固定保存，登录和后续签到使用同一个设备 ID 成功率更高。")


def main():
    parser = argparse.ArgumentParser(description="米游社扫码登录获取 SToken")
    parser.add_argument(
        "--mode",
        choices=["app", "game"],
        default="app",
        help="app 为米游社 App 扫码（默认，不走 hk4e 接口，不会遇到 -3503）；game 为原游戏扫码链路",
    )
    parser.add_argument("--device-id", default="", help="设备 ID，留空则随机生成；重复登录建议固定同一个值")
    parser.add_argument("--device-name", default=DEVICE_NAME, help="设备名称")
    parser.add_argument("--device-model", default=DEVICE_MODEL, help="设备型号")
    parser.add_argument("--no-fp", action="store_true", help="不申请 device_fp")
    parser.add_argument("--no-exchange", action="store_true", help="不换 LToken / CookieToken")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    parser.add_argument("--qr-path", default="code.png", help="二维码图片保存路径")
    args = parser.parse_args()

    device = {
        "id": args.device_id or str(uuid.uuid4()).upper(),
        "name": args.device_name,
        "model": args.device_model,
        "fp": "",
    }
    if not args.no_fp:
        device["fp"] = request_device_fp(device)

    if args.mode == "app":
        stoken, account_id, mid = login_by_app(device, args.qr_path)
    else:
        qr_url, app_id, ticket, qr_device = get_qr_url()
        show_qrcode(qr_url, args.qr_path)
        uid, game_token = check_login(app_id, ticket, qr_device)
        mid, stoken = get_stoken_by_game_token(uid, game_token)
        account_id = uid

    ltoken = None
    cookie_token = None
    if not args.no_exchange:
        ltoken = exchange_token(device, stoken, mid, 2)
        log.info("LToken 换取成功")
        cookie_token = exchange_token(device, stoken, mid, 4)
        log.info("CookieToken 换取成功")

    print_result(account_id, mid, stoken, ltoken, cookie_token, device, args.json)


if __name__ == '__main__':
    main()

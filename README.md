# mihoyo_login
扫码登录获取stoken

## 用法

```bash
python3 -m pip install -r requirements.txt

# 米游社 App 扫码
python3 qr_login.py
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--device-id` | 设备 ID，留空随机生成；建议固定一个值，填进 MihoyoBBSTools 的 `device.id` |
| `--device-name` / `--device-model` | 设备名称与型号 |
| `--no-fp` | 不申请 device_fp |
| `--no-exchange` | 不换 LToken / CookieToken |
| `--json` | 以 JSON 输出结果 |
| `--qr-path` | 二维码图片保存路径，默认 `code.png` |

## 说明

- 走米游社 App 的护照扫码（`x-rpc-app_id=bll8iq97cem8`），不经过 hk4e 游戏二维码接口，不会触发 `-3503` 那类风控报错。
- 启动时会向 `public-data-api` 申请 device_fp 并随登录、换票请求带上；申请失败只告警，不带这个头继续。实测签到接口并不强制校验 device_fp，这里申请是为了让设备档案更接近真实客户端。
- 登录成功后会用 SToken 换 LToken / CookieToken（V2 换票），默认直接打印可以贴进 MihoyoBBSTools `config.yaml` 的 `account` 与 `device` 段。

## 风控建议

实测签到接口并不校验请求里的 `x-rpc-device_id`（换成一个无关的随机 ID 也能签到成功），但**仍建议把脚本打印的 `account` 与 `device` 段写进主签到程序 MihoyoBBSTools 的配置文件**，让登录和签到共用同一套设备档案，以降低被风控的概率。

MihoyoBBSTools 的字段定义见其仓库的 `config/config.yaml.example`，对应关系是：

| 本脚本输出 | MihoyoBBSTools 配置字段 | 说明 |
| --- | --- | --- |
| `account.cookie` | `account.cookie` | 脚本已拼好 V2 凭据（`ltoken_v2` / `cookie_token_v2` / `stoken` / `stuid` / `mid`） |
| `account.stuid` | `account.stuid` | 账号 ID |
| `account.stoken` | `account.stoken` | SToken |
| `account.mid` | `account.mid` | 账号 mid |
| `device.id` | `device.id` | 该字段留空时主程序会随机生成，所以这里要固定填 |
| `device.name` / `device.model` | `device.name` / `device.model` | 与 `device.id` 成套 |
| `device.fp` | `device.fp` | 脚本向官方接口申请的 device_fp |

也就是脚本打印的这两段可以整体贴过去：

```yaml
account:
  cookie: "ltoken_v2=...;cookie_token_v2=...;stoken=v2_...;stuid=...;mid=..."
  stuid: "..."
  stoken: "v2_..."
  mid: "..."
device:
  name: "Xiaomi MI 6"
  model: "Mi 6"
  id: "8F14E45FCEEA167A5A36DEDD4BEA2543"
  fp: "38d7ef1a2b3c4"
```

第一次登录时就把设备 ID 定下来，脚本会连同 device_fp 一起打印：

```bash
python3 qr_login.py --device-id 8F14E45FCEEA167A5A36DEDD4BEA2543
```

之后每次重新扫码都用同一个 `--device-id`，主程序那边的 `device` 段不用再改。

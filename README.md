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
| `--device-id` | 设备 ID，留空随机生成；建议固定一个值并写进主签到程序的配置 |
| `--device-name` / `--device-model` | 设备名称与型号 |
| `--no-fp` | 不申请 device_fp |
| `--no-exchange` | 不换 LToken / CookieToken |
| `--json` | 以 JSON 输出结果 |
| `--qr-path` | 二维码图片保存路径，默认 `code.png` |

## 说明

- 走米游社 App 的护照扫码（`x-rpc-app_id=bll8iq97cem8`），不经过 hk4e 游戏二维码接口，不会触发 `-3503` 那类风控报错。
- 启动时会向 `public-data-api` 申请 device_fp 并随登录、换票请求带上；申请失败只告警，不带这个头继续。实测签到接口并不强制校验 device_fp，这里申请是为了让设备档案更接近真实客户端。
- 登录成功后会用 SToken 换 LToken / CookieToken（V2 换票），默认直接打印可以贴进 `config.yaml` 的 `account` 与 `device` 字段。

## 风控建议

实测签到接口并不校验请求里的 `x-rpc-device_id`（换成一个无关的随机 ID 也能签到成功），但**仍建议把这里的设备 ID 填进主签到程序的配置文件**，让登录和后续签到使用同一套设备档案（`--device-id` + `device.id`、`device.name`、`device.model`、`device.fp`），以降低被风控的概率。

具体做法：

```bash
# 第一次登录时指定设备 ID，脚本会把它和 device_fp 一起打印出来
python3 qr_login.py --device-id 8f14e45fceea167a5a36dedd4bea2543
```

把输出里 `device:` 那几行原样写进主程序的 `config.yaml`，之后每次重新扫码都用同一个 `--device-id`。

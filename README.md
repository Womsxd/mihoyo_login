# mihoyo_login
扫码登录获取stoken

## 用法

```bash
python3 -m pip install -r requirements.txt

# 米游社 App 扫码（默认）
python3 qr_login.py

# 原游戏扫码链路
python3 qr_login.py --mode game
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--mode {app,game}` | `app` 为米游社 App 扫码（默认），`game` 为原游戏扫码链路 |
| `--device-id` | 设备 ID，留空随机生成；同一账号重复登录建议固定 |
| `--device-name` / `--device-model` | 设备名称与型号 |
| `--no-fp` | 不申请 device_fp |
| `--no-exchange` | 不换 LToken / CookieToken |
| `--json` | 以 JSON 输出结果 |
| `--qr-path` | 二维码图片保存路径，默认 `code.png` |

## 说明

- 默认走米游社 App 的护照扫码（`x-rpc-app_id=bll8iq97cem8`），不经过 hk4e 游戏二维码接口，因此不会出现 `-3503` 这类风控报错。
- 启动时会向 `public-data-api` 申请 device_fp。签到类接口会校验设备指纹，随机生成的串不被接受；申请失败不影响登录，只是后续请求不带这个头。
- 登录成功后会用 SToken 换 LToken / CookieToken（V2 换票），默认直接打印可以贴进 `config.yaml` 的 `account` 与 `device` 字段。
- 设备 ID 建议固定保存（`--device-id`），登录与后续签到使用同一台设备，成功率更高。

from getpass import getpass
import os
from jarvis.core.profile import Profile
from jarvis.engines.connection import ConnectionIssue, clean_key, direct
from jarvis.runtime.session import Harness

def main():
    url = os.getenv("JARVIS_BASE_URL", "https://api.deepseek.com")
    model = os.getenv("JARVIS_MODEL", "deepseek-flash")
    app = Harness(url, model, os.getenv("JARVIS_API_KEY"))
    app.attach(Profile(app.identity.path.parent))
    print("JARVIS  |  Hermes   /connect 连接模型   /reset 清空上下文   /quit 退出")
    print(f"模型 {model}   服务地址 {url}   本地报时无需联网")
    welcome=app.identity.welcome()
    if welcome:
        print("AI 助手 >",welcome)
    print("当前称呼",app.identity.display,"  /name 修改名字")
    while True:
        try:
            text = input("你 > ").strip()
            if not text:
                continue
            if text == "/quit":
                app.browser.close()
                break
            if text == "/connect":
                print("当前会话最近六轮将随新消息发给上述模型。连接后从空会话开始。")
                key = clean_key(getpass("API Key（不回显，仅本次运行）> "))
                direct(url, model, key)
                app.browser.close()
                app = Harness(url, model, key)
                app.attach(Profile(app.identity.path.parent))
                print("模型验证成功。")
                continue
            if text == "/reset":
                app.reset()
                continue
            app.interrupt.clear()
            reply = app.turn(text,automatic=True)
            if reply.pending and app.plan and app.plan.index==0 and len(app.plan.steps)>1 and text!="/plan":
                print(app.plan.report())
            if reply.tools:
                print("工具", ", ".join(reply.tools))
            print(app.identity.display,">", reply.text)
            if reply.suggestion:
                print("学习建议 >",reply.suggestion)
        except (KeyboardInterrupt, EOFError):
            break
        except ConnectionIssue as exc:
            print(str(exc))
        except Exception as exc:
            print("本轮失败，请检查模型配置或网络。", type(exc).__name__)


if __name__ == "__main__":
    main()

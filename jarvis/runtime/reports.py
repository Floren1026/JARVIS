from .session import Harness
from jarvis.core.policy import Policy

def report(profile,job,generate):
    i,prompt,token=job
    try:
        result=generate(prompt)
        if not result:
            raise ValueError()
        ok=True
    except Exception as exc:
        result="生成失败，请检查连接或模型。"+type(exc).__name__
        ok=False
    return profile.finish(i,token,result,ok)


def run_report(profile, job, engine):
    def generate(prompt):
        worker=Harness(engine.url,engine.model,engine.key)
        worker.policy=Policy("plan")
        try:
            result=worker._engine().run_conversation(prompt,conversation_history=[],
                system_message="只根据本次任务要求生成中文文字报告。不可操作电脑或假称查询了实时资料。")
            if not result.get("failed") and not result.get("interrupted"):
                return result.get("final_response")
        finally:
            worker.browser.close()
    return report(profile,job,generate)

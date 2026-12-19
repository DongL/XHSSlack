"""Entirely synthetic offline fixtures."""
def mention(cmd, number=1):
    return {"type": "app_mention", "channel": "CDEMO01", "user": "UDEMO01",
            "text": "<@UBOT001> " + cmd, "ts": f"{number}.000001", "thread_ts": "1.000001"}

class FakeAPI:
    def status(self):
        return True

    def search(self, query, latest):
        return [{"id": f"sample-{i}", "xsecToken": f"LOCAL_ONLY_{i}", "modelType": "note",
                 "noteCard": {"displayTitle": title, "user": {"nickname": "示例作者"},
                              "interactInfo": {"likedCount": "23", "commentCount": "2"}}}
                for i, title in enumerate(["大宁周末散步路线（演示）", "公园旁的书店（演示）"], 1)]

    def detail(self, note):
        return {"note": {"noteId": note.ident, "title": note.label.splitlines()[0],
                         "desc": "从地铁站出发，沿公园步道散步，再到附近书店坐一会儿。"},
                "comments": {"list": [{"content": "请问步行需要多久？"}, {"content": "大约半小时。"}]}}

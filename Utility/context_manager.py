import copy
import json
from openai import AsyncOpenAI
import os

SUMMERY_PROMPT = """Summarize this coding session concisely for the next turn.
                Preserve ONLY:
                1. User's goal and constraints
                2. Files created, read, or modified (exact paths)
                3. Key decisions, bugs found, and fixes applied
                4. Current status and next step
                Drop raw file contents and verbose logs and raw code.
        """



async def fit_to_budget(messages : list[dict] ,client : AsyncOpenAI,max_tokens : int = 5000)->list[dict]:

    def tokens (messages : list[dict])->int:
        return len(json.dumps(messages,ensure_ascii=True))
    
    print(tokens(messages))

    # 1. Already fits ? Do nothing
    if tokens(messages) <=max_tokens:
        return messages
    

    #2. Step A: Clear bulky tool outputs from older messages (keep last 4 intact)
    msgs = [m.copy() for m in messages]
    for i in range(1,max(1,len(msgs)-4)):
        if msgs[i].get('role') == 'tool' and len(msgs[i].get("content","")) > 300:
            msgs[i]['content'] = '[Old tool output cleared]'
    
    if tokens(msgs) <= max_tokens:
        return msgs
    
    # 3. Step B: Collect oldest turns until we fit, then summarize them
    dropped = []
    # 3 . Step B : Still too big ? Drop oldest turns one by one (always stopping at a 'user'messages)
    while tokens(msgs) > max_tokens and len(msgs) > 2:
        next_user = next((i for i in range(2,len(msgs)) if msgs[i]['role'] == 'user'),None)
        if next_user is None:
            break
        msgs = [msgs[0]] + msgs[next_user :]
        dropped.extend(msgs[1:next_user])
    
    if  dropped:
        # Turn dropped messages into plain text so the summarizer stays cheap
        transcript = json.dumps(dropped,ensure_ascii=False)

        res = await client.chat.completions.create(
            model = os.getenv("MODEL_NAME"),
            messages=[
                {"role" : "system" , "content" : SUMMERY_PROMPT},
                {"role" : "user" , "content" : transcript}
            ]
        )
        summery_msg = {
            "role" : "user",
            "content" : f"[SUMMERY OF EARLIER CONVERSATION]\n{res.choices[0].message.content}",
        }
        msgs = [msgs[0] , summery_msg] + msgs[1:]
    
    return msgs

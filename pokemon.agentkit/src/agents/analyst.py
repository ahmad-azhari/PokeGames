from agents.prompts import analyst_prompt
from openai import OpenAI

class AnalystAgent:
    def __init__(self):
        self.client = OpenAI()

    def run(self, investigation):
        prompt = analyst_prompt.format(investigation=investigation)
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content

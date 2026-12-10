import json

from finsight.agents.planner import PlannerAgent, route_after_plan

if __name__ == "__main__":
    question = input("Analyst question: ")
    update = PlannerAgent().run({"question": question, "model_calls": 0})
    print(
        json.dumps(
            {
                **update,
                "facets": [f.model_dump() for f in update["facets"]],
                "next_node": route_after_plan(update),
            },
            indent=2,
        )
    )

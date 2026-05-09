import pandas as pd
from datetime import datetime, timedelta

def main():
    now = datetime.now()
    data = [
        {
            "ConversationId": "CID-12345",
            "RunDate": now.strftime("%Y-%m-%d %H:%M:%S"),
            "MessageSubject": "PR2 BSP Fail during boot",
            "From": "RD_Team@asus.com",
            "ReceivedTime": (now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
            "Project": "PR2",
            "Summary": "[Issue]\nBoot fail on test unit\n\n[Status]\n- Under investigation\n\n[Impact]\nHigh, blocks testing\n\n[Action]\n- Please provide logs\n\n[Owner]\nEE Team",
            "Owner": "EE Team",
            "ActionItem": "Please provide logs",
            "Others": "",
            "Priority": "High",
            "DueDate": (now + timedelta(days=2)).strftime("%Y-%m-%d")
        },
        {
            "ConversationId": "CID-67890",
            "RunDate": now.strftime("%Y-%m-%d %H:%M:%S"),
            "MessageSubject": "N1x Power consumption data",
            "From": "PM_Team@asus.com",
            "ReceivedTime": (now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
            "Project": "N1x",
            "Summary": "[Issue]\nPower data needs review\n\n[Status]\n- Data collected\n\n[Impact]\nNone\n\n[Action]\n- Review by Friday\n\n[Owner]\nRD Team",
            "Owner": "RD Team",
            "ActionItem": "Review by Friday",
            "Others": "Link to file",
            "Priority": "Medium",
            "DueDate": (now + timedelta(days=4)).strftime("%Y-%m-%d")
        }
    ]
    df = pd.DataFrame(data)
    df.to_excel("ESAS_temp.xlsx", index=False)
    print("Created mock ESAS_temp.xlsx with 2 records.")

if __name__ == "__main__":
    main()

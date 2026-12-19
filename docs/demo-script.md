# Demo recording (target 2:20; under 3 minutes)

Record your actual browser and terminal. Narrate in your own words. Never imply a real centre adopted the product. If you deploy AWS, show the actual stack and endpoint; otherwise explicitly show local Boto3 use and the custom adapter.

- 0:00–0:18: "A cold morning at a community service centre can mean waiting outside even when a limited number of seats are available indoors. WarmWindow explores a way to manage that waiting space."
- 0:18–0:45: Open the app. Show six 15-minute slots, separate standard/accessibility counts and the fictional-data notice.
- 0:45–1:15: Select 10:15 and Accessible, reserve twice. Show first reserved, second waiting. Release first in the table; show second promoted and refresh.
- 1:15–1:45: Open `app/store.py` and show Boto3 `get_item`, conditional `put_item` and conflict retry. Explain the local adapter is SQLite, not actual DynamoDB. If actually deployed, show real services instead.
- 1:45–2:03: Run `python -m unittest discover -s tests -v`. Point to the concurrent six-request test. Show real test output.
- 2:03–2:20: State AI assistance and what you personally learned. Mention limitations (fictional demo, authenticated accounts and real-centre pilot still needed).

Upload to YouTube public/unlisted and verify in an incognito browser. Use the actual public GitHub URL. Do not claim awards or real-world results.

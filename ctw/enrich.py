"""Stage 1c: list the post ids whose media / reply-target need one get_posts_by_ids call
(<=100 ids = 1 read). The agent saves the response to data/<h>/pages/zz_enrich.json and re-runs ingest."""
import json, sys
from .common import load, save
def run(handle):
    S = load(handle, 'stats.json')
    ids = []
    for k in ('top_original_ids', 'top_reply_ids', 'build_ids', 'top_quote_ids'):
        for i in S[k]:
            if i not in ids: ids.append(i)
    ids = ids[:100]
    req = {"tool": "x.get_posts_by_ids", "save_to": f"data/{handle}/pages/zz_enrich.json",
           "arguments": {"ids": ids,
             "expansions": ["attachments.media_keys", "in_reply_to_user_id", "author_id", "referenced_posts"],
             "post.fields": ["created_at", "public_metrics", "attachments", "note_post", "text", "conversation_id", "entities"],
             "media.fields": ["type", "url", "preview_image_url", "width", "height", "variants", "media_key"],
             "user.fields": ["username", "name"]}}
    save(handle, 'enrich_request.json', req)
    print(json.dumps(req['arguments']))
if __name__ == '__main__':
    run(sys.argv[1])

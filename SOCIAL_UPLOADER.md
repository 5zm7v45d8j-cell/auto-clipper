## Queue uploader: safe workflow

The uploader is deliberately **dry-run first**. It accepts only queue entries with
both `approval_status="approved"` and `rights_confirmed=true`.

### Recommended operator workflow

```bash
python tagesablauf.py generieren ./recordings/authorized-vod.mp4 --streamer "Creator" --queue ./state/pending_approval.json
python tagesablauf.py pruefen --queue ./state/pending_approval.json
python tagesablauf.py status --queue ./state/pending_approval.json
python tagesablauf.py trockenlauf --queue ./state/pending_approval.json
python tagesablauf.py hochladen --platforms youtube tiktok --queue ./state/pending_approval.json
```

YouTube remains private by default. TikTok uses its inbox/draft endpoint unless
direct posting is explicitly enabled in the uploader.

### Queue guarantees

- Generated clips enter as `pending_approval`, with `rights_confirmed=false`.
- Re-running generation is idempotent for the same source and output path.
- Each successful render is queued immediately; a later render failure does not
  discard earlier completed clips.
- Queue writes use a same-directory temporary file, flush data, and atomically
  replace the target.
- The uploader re-reads approval and rights immediately before each platform request.
- A completed remote upload is recorded even if approval is revoked mid-flight,
  preventing duplicate retries. The clip is marked fully uploaded only if live
  approval and rights confirmation still hold.

Atomic replacement protects against partially written JSON files. It is not a
cross-process transaction or distributed lock; run only one uploader process per
queue at a time. Store credentials in environment variables or a secret manager,
never in Git.

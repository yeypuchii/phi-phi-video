# Security

## Report a problem

Do not open a public issue for a security problem. Use the private report of GitHub: on the **Security** tab of the repo, click **Report a vulnerability**. We answer in 7 days.

Examples of security problems:

- A tool sends a key, a file, or a transcript to a place that the docs do not name.
- A tool runs code from a file that a user downloads (a prompt, a clip, a transcript).
- The check of `tools/check.sh` does not find a key that it must find.

## Keys and private material

- Keep all keys in `.env`. Git does not keep this file.
- `sh tools/check.sh` scans the files for keys, tokens and private home paths. CI runs it on each pull request.
- Your footage, transcripts, content bank and private brands stay on your computer. Do not commit them to a public repo.
- The prompt library and other downloaded text is text from strangers. Read it before an agent uses it.

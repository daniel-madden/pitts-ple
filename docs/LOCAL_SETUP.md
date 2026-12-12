# Local setup
Clone with `git clone https://github.com/daniel-madden/pitts-ple.git`, enter pitts-ple and run ./scripts/setup.sh then ./scripts/start.sh. Use one process on loopback. Settings live under .lab. Run ./scripts/test.sh for offline tests.

Run ./scripts/upstream.sh to prepare and validate the separate pinned Google checkout (default ../ple, override with absolute PLE_ROOT). Do not modify the sample. Install Docker Engine and start it, then run `uv tool install harbor==0.20.0 --with websockets`. Use a dedicated Linux evaluator host with sufficient disk and CPU per upstream eval/README.md.
In Tasks and Runs, start the mocked cistern task. Set repairs to zero to retain the initial failure. Cancel a repeat before it finishes. Expand a result to inspect evidence.

"""Checks the agent files in the project and how the local server sends them.
Start the server first (start.bat), then run:  python tools/check_runtime.py [port]   (default 5520)
"""
import hashlib, os, sys, urllib.request
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
EXPECTED = {
 "runtime/kernel.js": "b8d3522e45bdc6c08fa524cfcb8dbeaa",
 "runtime/trace.js": "187d690e4b035be91cc18dfaab8fb009",
 "runtime/discovered-actions.js": "fa1e21467610d7c7f3723b82e746091c",
 "runtime/sandbox.js": "ca1620bc78925803eb707ea2f7227ec3",
 "runtime/model.js": "69cb58fbf0053a8fac968f77e76eb24d",
 "runtime/form-actions.js": "4cdbae84e4bcb978b0026fbe55da530f",
 "runtime/runner.js": "ec86a4174e8ad52fd7d2bbdfe26f7363",
 "runtime/hocon.js": "66ceeaef85bbd29ab24dc00270904888",
 "runtime/cruse.js": "5dde8f3ad80d91a01457f39ca531ad7f",
 "runtime/provider-error.js": "7783b7a0582faf9ef51756d6bda17305",
 "runtime/ui.js": "72f0748bd2b8f543bdf6ba764f2c7b31",
 "runtime/README.md": "8745a3bbe5f9565738eb67d5e2751bf9",
 "runtime/in-use-line.js": "a4b14611345f240ea2263802c5cbbe8f",
 "runtime/langchain-runner.mjs": "d3d6a85fa7be754a07e8875804ee9b14",
 "runtime/enter-key.js": "bdd93d2bc6d13d09ac63819b8a9e0936",
 "runtime/actions.js": "850f232952822d8952c11b2a9abfee0b",
 "runtime/index.js": "28afe2b652e193b9c456de0e7151ece7",
 "runtime/web-crypto.js": "a465cefdca64164d3f29b140be6616b5",
 "runtime/execution-stream.js": "5fd7f9b4fb644efb0944148d7e6b5299",
 "runtime/engine.js": "743920ddf0e528da2c513d6e04ebec3c",
 "runtime/action-transport.js": "5ae9e64108d4f8a87faaabe88f299695",
 "runtime/otari-connect.js": "79c382c175c5b6fc4bb3e3b208d74e0c",
 "runtime/openrouter-connect.js": "9f0f6baaaafd6e799a6229b8118ae836",
 "runtime/trusted-types.js": "ca899648fa3c906b839729124b603e92",
 "runtime/mcp.js": "f79dd02871d937d6cbabf90153eca546",
 "runtime/LICENSE.txt": "e23fadd6ceef8c618fc1c65191d846fa",
 "runtime/turn-control.js": "56e7f78b6220221431486f6ade9e409f",
 "runtime/cruse-render.js": "c554847b5f59eb1fa21d6713a78323fd",
 "runtime/remote.js": "f6f232383cfff4f41e384b2af085ca6d",
 "runtime/sandbox-worker.js": "bd6046b9223652cdda4faaaba0b07540",
 "runtime/turn-status.js": "a6b595b0bb4841097f77e2af6aba135d",
 "runtime/byok.js": "889343ff61fb0c207b3472bc91ed82db",
 "runtime/llm.js": "3542223132976174502868ed8e0bc06f",
 "runtime/action-bridge.js": "0b8fcd277b76667a36d14d0eae9dbf03",
 "runtime/generated/graph.gen.mjs": "7fef5ecc31dbe8023fa01b9acb81a0b9",
 "runtime/generated/validation.gen.mjs": "7a461f6d86eb4211937d246244fe6848",
 "runtime/generated/agent-runner.bundle.js": "8f2fdfd7f778cfab36956cf65f276eb1",
 "runtime/generated/sly_data.gen.mjs": "5652ba4eca3aec189475874f773c3970",
 "site.js": "68deffdacb9b1de538ddf395277f4020",
 "site-actions.js": "c20867feaa1a577ed7473edddba8c06c",
 "agent-manifest.json": "bc1eab55be352500854d0db746cff83d",
 "deepwatch.network.json": "b659057d26369511053ddb3f57c7e996",
 "links.json": "37cf97f31140c8a0e457bc2d6c24088a"
}
bad = 0
for rel, md5 in sorted(EXPECTED.items()):
    if not os.path.exists(rel):
        print("MISSING ", rel); bad += 1; continue
    got = hashlib.md5(open(rel, "rb").read()).hexdigest()
    if got != md5:
        print("DIFFERENT", rel, os.path.getsize(rel), "bytes"); bad += 1
print("files checked:", len(EXPECTED), "problems:", bad)
port = sys.argv[1] if len(sys.argv) > 1 else "5520"
for rel in ["runtime/index.js", "runtime/kernel.js", "runtime/generated/graph.gen.mjs", "runtime/ui.js", "site-actions.js"]:
    try:
        r = urllib.request.urlopen("http://127.0.0.1:%s/%s" % (port, rel))
        print(r.status, r.headers.get("Content-Type"), rel)
    except Exception as e:
        print("ERROR", rel, e)

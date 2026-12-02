# Run AI Telephone

Download the ZIP for your operating system and **extract it first**. Keep the
entire extracted `AI-Telephone` folder together. Do not launch files from inside
the ZIP preview.

**Mac:** double-click `Start-AI-Telephone.command`, then choose:

1. **AI Telephone only**
2. **Exhibition uploader only**
3. **Both**

For the PC-hosted demo, follow [the PC/Mac setup](exhibition/home/README.md): the PC owns uploads, models and OneDrive; the Mac is only the display/button station. Pair it once with `Start-AI-Telephone.command --configure-host`.

For the legacy local options 2 and 3, choose the local OneDrive archive folder once; the launcher remembers it. The launcher can also remember your Cloudflare tunnel token privately and start the connector automatically. Keep the launcher terminal open; Ctrl+C stops the selected apps safely. See [the exhibition guide](exhibition/README.md) for physical consent, tunnel setup and uploader details.

**Windows:** double-click `Start-AI-Telephone.cmd`.

A terminal window opens automatically to show setup progress. You do not need
to open Terminal yourself or type any commands. Leave that window open while
using the system.

The launcher guides you through installing Python 3.12 and Ollama if missing, installs the project dependencies, downloads missing models, and opens the controller. First setup needs internet and several GB of disk space. No paid API key is needed. If model access requires authentication, use your own Hugging Face account.

When the controller opens, enter a starting prompt and click **Start live demo**. Click **Present on this laptop** for the combined display. Keep the terminal open. Click **Stop** and wait before closing it.

For continuous generation, select **Continuous testing** in the controller. For saved playback, select a run in the archive and click **Replay run**.

Other display laptops need only a browser and the host's display URL; they do not need Python or models.

See [README.md](README.md) for setup details, troubleshooting, accounts, recording, and LAN displays.

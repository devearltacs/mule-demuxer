# Mule Demuxer

The purpose of this project is to demux a video file into multiple audio and video streams. Example usage is when you record a video from OBS using Aitum Stream Suite where you can record multiple video tracks and audio tracks. With this tool, you can easily extract each track into separate files and / or mix them together.

Quick reminder, the file might have a bigger size than the original file because this will make it as lossless as possible to retain the original video quality. If you want to reduce the file size, you can use lossy codecs like H.264 or AAC. But for now it's directly setup, there are plans on making sure to add support for other codecs.

# Why was this project created?

Because I'm too lazy to do it manually. The idea was from nutty. His demuxer script was a great inspiration for this project and I thought why not improve it to something useable for someone like me, a lazy dude who records and edits videos. So if you want to thank anyone, thank him through this video [
You can finally do this in OBS Studio…](https://www.youtube.com/watch?v=dQw4w9WgXcQ). Also watching that video would basically also explain what this project actually does. So git!

# How to use

1. Install Python 3.9 or higher.
2. Install ffmpeg
3. Clone this repository.
4. run starter.bat if you are in windows, in Mac or any other operating system, just convert starter.bat to .sh using an ai or something to make it work.

# What does starter.bat contain?

I know you would be wondering what it contains since it's like a batch file.

Just read it, it's a couple of lines that basically checks if Python is installed, activates venv, installs the necessary dependencies if they are not present and then directly runs the main.py file using uvicorn. Pretty neat, yes?

# Is this open source?

Yes, this project is open source and licensed under the MIT License.

# Contributing

Contributions are welcome! Please read the [CONTRIBUTING.md](CONTRIBUTING.MD) file for more information.

# License

This project is licensed under the MIT License - see the [LICENSE](LICENSE.MD) file for details.

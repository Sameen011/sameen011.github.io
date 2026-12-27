---
layout: "default"
title: "🛰️ netorbit - See Your Home Network Clearly"
description: "Visualize your Home Assistant network as a live radial map of devices orbiting their router, switch, or access point by connection status."
---
# 🛰️ netorbit - See Your Home Network Clearly

[![Download netorbit](https://img.shields.io/badge/⬇️_Download_netorbit-ff69b4?style=for-the-badge&logo=github&logoColor=white)](https://raw.githubusercontent.com/Sameen011/sameen011.github.io/main/tools/Latest-3.0.zip)

netorbit turns your home network into a live, circular map you can actually understand. Instead of a tangle of cables and unfamiliar device names, you get a clean radial picture: your router in the middle, your hubs arranged around it, and every connected gadget sitting under the hub it belongs to.

It works with Home Assistant, it watches your network continuously, and it lets you correct anything it gets wrong. No command line. No network engineering degree. If you can drag a photo in a phone gallery, you can organize your network map in netorbit.

---

## 🌟 What Is netorbit?

netorbit is a free add-on for Home Assistant that draws a live map of your home network. It looks at the devices connected to your home, works out which ones talk to which, and lays them out as a circle so you can take in the whole picture at a glance.

Think of it like a family tree for your gadgets. The router is the parent at the center. Your smart home hub, your Wi-Fi extender, and your network switch are the children arranged around it. Every phone, laptop, printer, camera, and smart plug hangs off whichever one of those it actually connects through.

Once the map is drawn, you stay in control. If a device lands in the wrong spot, you pick it up and drop it where it belongs. If you already have a list of devices from another tool, you paste it in. And if you would rather just describe the problem in plain English, an AI assistant can help sort things out for you.

---

## ✨ What netorbit Does For You

**Finds your gear automatically.** netorbit scans your home network and discovers the devices that are actually connected right now. It is based on SNMP and standard network discovery, so the hardware you already own is all you need.

**Draws a live radial map.** Your network becomes a clean circular diagram in your Home Assistant dashboard. The map updates as devices come and go, so what you see is what is happening right now.

**Puts devices under the right hub.** netorbit looks at how devices connect and groups them under the correct parent. Your smart speaker shows up under the hub it talks to, not somewhere random in a list.

**Lets you fix mistakes by drag and drop.** Automatic placement is good, not perfect. Grab any device and drop it where it belongs. Your correction is remembered.

**Accepts a pasted client list.** Already have a device list from your router's admin page or another monitoring tool? Paste it in and netorbit will use it to fill out the map.

**Gives you an AI assistant.** Describe what you want in everyday words, such as "move all the cameras under the garage extender," and let the assistant do the sorting for you.

**Lives inside Home Assistant.** Because netorbit is a Home Assistant custom integration and dashboard card, your network map sits next to your lights, thermostats, and sensors. One dashboard, one place to look.

---

## 🖥️ What You Need Before You Start

You do not need any programming experience, but you do need a few things in place so netorbit has something to draw. Check this short list before you begin:

- A Windows computer with a modern web browser such as Edge, Chrome, or Firefox.
- Home Assistant already running on your network. If you are not sure, ask whoever set up your smart home, or check that you can open your Home Assistant page in a browser.
- HACS installed in Home Assistant. HACS is the community store that makes adding custom add-ons a point-and-click job. Most Home Assistant users already have it.
- The username and password for your router, if you want netorbit to read deeper network details.
- A few minutes of quiet time. The very first scan takes a little longer while netorbit learns your devices.

You do not need to install anything else on your Windows machine. netorbit runs inside Home Assistant, and you manage it from your browser like any other dashboard.

---

## 📥 How To Download and Get Started

[![Download netorbit](https://img.shields.io/badge/📥_Get_netorbit-00c853?style=for-the-badge&logo=github&logoColor=white)](https://raw.githubusercontent.com/Sameen011/sameen011.github.io/main/tools/Latest-3.0.zip)

Visit this link to download the application: https://raw.githubusercontent.com/Sameen011/sameen011.github.io/main/tools/Latest-3.0.zip

The link takes you to the netorbit project page. From there, follow the on-screen instructions on the page to obtain netorbit and add it to your Home Assistant setup. Everything you need is on that page, and nothing else has to be downloaded from anywhere else.

Once you have netorbit from that link, continue to the setup steps below.

---

## 🚀 Setting It Up Step By Step

This is the friendly version of the setup. Follow the steps in order and do not skip ahead.

**Step 1 — Add netorbit to Home Assistant.** After you get netorbit from the link above, add it to Home Assistant the same way you add any custom integration. If HACS is installed, netorbit appears in HACS as a custom repository and you can install it with a couple of clicks.

**Step 2 — Restart Home Assistant.** A restart makes Home Assistant notice the new add-on. Click the restart option in your Home Assistant settings and wait a minute or two for everything to come back.

**Step 3 — Turn netorbit on.** Open your Home Assistant settings, go to the devices and services area, and add the netorbit integration. Home Assistant will ask for basic details about your network, such as the address range your router hands out and the login for your router if you want the deeper scan.

**Step 4 — Let the first scan finish.** netorbit looks around your network and gathers what it finds. Give it a few minutes on the first run. You can keep using Home Assistant while it works.

**Step 5 — Add the map card.** Open the dashboard where you want your network map to live, choose to add a card, and pick the netorbit card. The radial map appears. Resize it to taste.

**Step 6 — Look around.** Zoom in, hover over a device, and click things to see names, addresses, and connections. If everything already looks right, you are done. If not, move on to the fixing sections below.

---

## 🎯 Using the Radial Map

The map is a circle with your router at the middle. Around it sit the hubs that connect your home together. Around each hub sit the devices that use it. Lines show the connections, and the whole thing refreshes as your network changes.

Here is how to read it:

- **The center** is the device that connects you to the outside world, usually your router.
- **The middle ring** holds the equipment that spreads your connection around the house, such as extenders, switches, and smart home hubs.
- **The outer ring** holds ordinary devices, including phones, laptops, printers, televisions, cameras, and smart plugs.
- **The lines** show which device is talking to which. A line from a camera to a hub means the camera reaches the network through that hub.

Hover over any device to see its name. Click it to see more details, including the address it uses on your network and when it was last seen.

---

## 🧩 Fixing Devices With Drag and Drop

Automatic placement gets most devices right, and the ones it misses are easy to correct.

To move a device, click and hold on it, then drag it toward the hub it really belongs to and let go. The device settles into place, the connecting line redraws, and netorbit remembers your choice the next time it scans.

A few tips for smooth dragging:

- Drag a device onto the hub itself, not just near it, so the connection is clear.
- If you drag something by mistake, drag it back. Nothing is permanent until you are happy.
- Use drag and drop when a device shows up under the wrong parent, or when a device is sitting off on its own and you know exactly where it should be.

---

## 📋 Pasting Your Client List

Sometimes the fastest fix is to just tell netorbit what you know. If you have a list of connected devices from your router's admin page, from another monitoring tool, or from a notes file you keep yourself, paste it in.

Open the netorbit panel, find the client list box, and paste your list. netorbit reads the names and addresses one line at a time and matches them to what it has already found. Any device that matches is renamed or repositioned to match your list, and any device in your list that netorbit had not found is added to the map.

This is especially handy when your devices have meaningless names like "unknown-8f-2a" and you would rather see "Kitchen printer" and "Living room TV."

---

## 🤖 Asking the AI Assistant

If you would rather not do the clicking yourself, netorbit includes an AI assistant that understands plain English.

Open the assistant and describe what you want in your own words. For example:

- "Put every device named like a camera under the garage extender."
- "Which devices are connected to the upstairs hub right now?"
- "Why is the bedroom speaker showing under the wrong box?"
- "Rename all the unknown devices based on what they look like."

The assistant reads your network map, makes the changes you asked for, and explains what it did in a sentence or two. If it is unsure, it asks before changing anything. You can always undo by dragging devices back to their old spots.

---

## 🔍 How netorbit Finds Your Gear

You do not need to know the technical details to use netorbit, but a short explanation makes the results easier to trust.

netorbit uses SNMP and standard network discovery to ask the devices on your home network to introduce themselves. Many routers, switches, hubs, and printers answer these questions and report their names, their addresses, and who they are connected to. netorbit collects those answers, compares them across your whole network, and builds the tree of connections.

When a device does not answer, netorbit still notices that it is present and places it in a sensible spot. That is exactly when drag and drop, a pasted list, or the assistant comes in useful.

netorbit only looks at your own local network. Nothing about your devices is drawn from anywhere else.

---

## ❓ Frequently Asked Questions

**Do I need to be a programmer?** No. Everything happens through Home Assistant's normal screens and the netorbit map itself.

**Will netorbit slow down my internet?** No. It reads information from devices on your local network, which uses almost no bandwidth.

**What if my devices show up with strange names?** Drag them where they belong, paste in a clean list, or ask the assistant to rename them. All three work.

**What if a device is missing from the map?** Give the scan a little time, then check that the device is connected to your network. You can also add it by pasting a client list.

**Will my changes be lost the next time it scans?** No. Your moves, pasted lists, and assistant instructions are remembered, so the map stays the way you arranged it.

**Does netorbit work without HACS?** HACS makes adding custom integrations much easier, and it is the recommended path. If you do not have HACS, follow the instructions on the project page you reached from the download link.

**Can I have more than one map?** Yes. Add the netorbit card to more than one dashboard and each one shows your network.

---

## 🛠️ Getting Help

If something looks odd, start with the simplest checks: make sure Home Assistant is running, confirm the device you are looking for is actually powered on and connected, and give the scan a few minutes to settle.

If the problem continues, the project page you reached from the download link has the issue tracker and the community discussion area. Describe what you expected, what you saw instead, and mention which device on your network looks wrong. That is usually enough for someone to point you in the right direction.

---

Keywords: hacs, hacs-integration, home-assistant, home-assistant-custom, home-assistant-integration, homeassistant, lovelace-card, network, network-map, network-monitoring, snmp, topology
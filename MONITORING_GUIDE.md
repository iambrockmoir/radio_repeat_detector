# 🔍 Song Repeat Detector - Database Monitoring Guide

## 📊 **MONITORING YOUR DATABASE**

You now have several ways to monitor what data is being written to the database:

### **1. Quick Status Check** ⚡
```bash
./quick_monitor.sh state
```
**Shows**: Current database state, songs played today, monitoring status

### **2. View Lambda Logs** 📋
```bash
./quick_monitor.sh logs
```
**Shows**: Recent Lambda function execution logs (last 30 minutes)

### **3. Real-time Monitoring** 🔄
```bash
./quick_monitor.sh monitor 15
```
**Shows**: Live database updates every 15 seconds (customizable interval)
**Use**: Perfect for tomorrow morning when monitoring starts at 8am PT

### **4. Complete Dashboard** 🚀
```bash
./quick_monitor.sh live
```
**Shows**: Current state + recent logs in one view

## 📅 **TOMORROW MORNING (8:00 AM PT) MONITORING**

### **What You'll See When Monitoring Starts:**

1. **7:59 AM PT**: `"status": "too_early"` - System waiting
2. **8:00 AM PT**: First song gets recorded
3. **8:01 AM PT**: New song - either recorded or marked as "same_song_playing"
4. **When repeat found**: 
   - `🔁 REPEAT DETECTED: [song name]`
   - `📱 SMS sent to +17802036982`
   - `🛑 MONITORING HALTED FOR TODAY`

### **Database Records You'll See:**

```
🎼 SONGS PLAYED TODAY:
   1. artist name – song title
      First played: 08:15:23 AM PT
   2. another artist – another song  
      First played: 08:32:45 AM PT
   3. artist name – song title     ← REPEAT!
      First played: 09:15:12 AM PT

🔁 REPEAT FOUND: artist name – song title
   Found at: 09:15:12 AM PT
   🛑 MONITORING HALTED FOR TODAY
```

## 🎯 **RECOMMENDED MONITORING WORKFLOW**

### **Tomorrow Morning:**
```bash
# 1. Check if system is ready (7:45 AM PT)
./quick_monitor.sh state

# 2. Start real-time monitoring (7:55 AM PT)
./quick_monitor.sh monitor 30

# 3. Watch for:
#    - 8:00 AM: First song recorded
#    - Throughout day: New songs added
#    - When repeat found: SMS sent + monitoring halted
```

### **Key Things to Watch For:**

✅ **Good Signs:**
- `✅ First play recorded: [song]` - New song logged
- `🎵 Same song still playing` - Correctly ignoring consecutive plays
- `🔁 REPEAT DETECTED` - Found a repeat (success!)
- `✅ SMS sent to +17802036982` - Alert delivered

⚠️ **Potential Issues:**
- `❌ Error messages` - Technical problems
- Multiple SMS for same song - Logic error (should be fixed now)
- No activity after 8am PT - System not running

## 🔧 **Manual Database Query**

You can also directly query the database:
```bash
# View all today's records
python monitor_db.py state

# Start real-time monitoring
python monitor_db.py monitor 20
```

## 📱 **SMS Confirmation**

When a repeat is found, you should receive:
```
🔁 Repeat detected: Artist Name – Song Title
```

The monitoring script will show:
```
🔁 REPEAT FOUND: artist name – song title
📱 SMS should have been sent!
🛑 MONITORING HALTED FOR TODAY
```

## 🗓️ **Daily Reset Verification**

Each day you'll see:
- Fresh database (no yesterday's songs)
- New date key (e.g., `2025-07-26`)
- Clean monitoring state
- System starts at 8am PT automatically

---

**Your system is ready! Tomorrow morning at 8am PT, start the real-time monitor and watch your radio contest detector in action!** 🎵🏆
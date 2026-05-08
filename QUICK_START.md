# 🚀 Control Center - Quick Start Guide

## ✅ Current Status

**Backend**: ✅ Running on port 8000  
**Frontend**: ✅ Running on port 5173  
**Build**: ✅ Successful (3.10s)  
**Imports**: ✅ All modules validated  

---

## 🎯 What to Test Now

### 1. **Open the Control Center**
```
http://localhost:5173
```

Login with your credentials.

---

### 2. **Dashboard Features**

#### A. Live Status Indicator
- Look for "Live" badge in top-right corner
- Should show:
  - 🟢 **Green "Live"** = WebSocket connected
  - 🟡 **Gray "Connecting..."** = Connecting

#### B. Live Metrics (6 Cards)
- **Total Employees** (Blue) - Count of all employees
- **Active Now** (Green) - Employees with is_active=true
- **Running Tasks** (Orange) - Tasks in pending/running status
- **Credits Left** (Red) - Placeholder for billing
- **Tasks Completed** (Purple) - Last 7 days
- **Tool Executions** (Cyan) - Last 24 hours

#### C. Employee Cards
Each card has:
- **Toggle Switch** (Top-right) - Click to pause/activate
  - Red = Active
  - Gray = Paused
- **Open Button** - Navigate to employee workspace (disabled when paused)
- **Edit Button** - Navigate to employee details
- **Delete Button** - Delete with confirmation prompt

#### D. Live Execution Graph
- **Empty State**: "Waiting for AI execution..."
- **Live Updates**: Nodes appear as tasks execute
- **Animation**: Running nodes pulse, edges animate
- **ReactFlow Controls**: Zoom, pan, reset

#### E. Activity Timeline
- **Auto-scroll Toggle** - Keep at bottom or manual scroll
- **Real-time Events** - New activities slide in from top
- **Color Coding**:
  - Green border = Success
  - Red border = Error
  - Blue border = Info
- **Timestamps**: "Just now", "5m ago", etc.

---

## 🧪 Test Scenarios

### Scenario 1: Toggle Employee Status
1. Find an employee card
2. Click the toggle switch
3. **Expected**:
   - Toggle animates (slides left/right)
   - Status badge changes (Active ↔ Paused)
   - "Open" button enables/disables
   - Border color changes (green ↔ gray)

### Scenario 2: Delete Employee
1. Click "Delete" button on employee card
2. **Expected**:
   - Confirmation prompt appears
   - If confirmed: Card disappears
   - If cancelled: Nothing happens

### Scenario 3: Navigate to Workspace
1. Ensure employee is Active (green toggle)
2. Click "Open" button
3. **Expected**:
   - Navigate to `/employee-workspace?employee={id}`

### Scenario 4: Monitor Live Activity
1. Create a task (from employee workspace)
2. **Expected**:
   - Activity appears in timeline immediately
   - Metrics update (Running Tasks count increases)
   - Execution graph shows nodes

---

## 🔍 Debugging

### Check WebSocket Connection
Open browser console (F12), look for:
```
✅ WebSocket connected
📡 WebSocket message: {...}
```

### Check API Calls
Network tab should show:
- `GET /metrics/dashboard?workspace_id=...` → 200 OK
- `GET /activity/recent?limit=50` → 200 OK
- `PATCH /employees/{id}/status` → 200 OK

### Check Backend Logs
```bash
# In backend terminal
tail -f backend.log
```

Look for:
- ✅ Metrics and Activity APIs registered
- WebSocket connection attempts
- API request logs

---

## 📊 Expected Responses

### GET /metrics/dashboard
```json
{
  "totalEmployees": 5,
  "activeEmployees": 3,
  "runningTasks": 2,
  "creditsLeft": 10000,
  "tasksCompleted": 15,
  "toolExecutions": 42
}
```

### PATCH /employees/{id}/status
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "name": "Support Agent",
  "is_active": false,
  "status": "paused"
}
```

### GET /activity/recent
```json
{
  "activities": [
    {
      "id": "1",
      "timestamp": "2024-03-31T10:30:00Z",
      "activity_type": "task",
      "actor": "Support Agent",
      "action": "Task created",
      "target": "Handle inquiry",
      "details": "Task assigned",
      "status": "success"
    }
  ],
  "count": 1
}
```

---

## 🎨 UI/UX Checklist

### Visual Polish
- [x] Premium red + black color scheme
- [x] Smooth animations on toggle switches
- [x] Hover effects on cards and buttons
- [x] Responsive grid layout
- [x] Scrollable employees section
- [x] Loading states (spinner)
- [x] Empty states (onboarding)

### Interactions
- [x] Toggle switches work
- [x] Buttons have hover/active states
- [x] Disabled state when paused
- [x] Confirmation on delete
- [x] Auto-scroll toggle
- [x] WebSocket reconnect

### Performance
- [x] Fast initial load
- [x] Smooth scrolling
- [x] No layout shifts
- [x] Efficient re-renders

---

## 🐛 Known Issues

### Backend Pending
- [ ] Execution logs table doesn't exist yet
  - **Impact**: Live execution graph shows empty state
  - **Workaround**: Will populate when execution_logs implemented

- [ ] Activity logs table doesn't exist yet
  - **Impact**: Activity timeline shows placeholder data
  - **Workaround**: Returns sample data for now

### Frontend Minor
- [ ] CSS warning in build (extra "}" in generated CSS)
  - **Impact**: None - build still succeeds
  - **Fix**: Low priority, doesn't affect functionality

---

## 🚀 Next Development Steps

### Immediate (Complete Backend Integration)
1. Create `execution_logs` table
2. Add WebSocket event broadcasting to execution engine
3. Create `activity_logs` table
4. Wire activity logging throughout the system

### Short-term (Enhanced Features)
1. Employee performance charts
2. Activity search and filtering
3. Execution graph history/replay
4. Export activity logs

### Long-term (Advanced Analytics)
1. Cost tracking per employee
2. Tool usage analytics
3. Success rate trends
4. Predictive insights

---

## 📝 Notes

- **WebSocket**: Stays connected across page navigation
- **Metrics**: Refresh every 30 seconds automatically
- **Activity**: Auto-scroll can be toggled on/off
- **Employees**: Toggle calls API immediately, no save button needed
- **Delete**: Permanent action with confirmation dialog
- **Paused**: Employees can't execute tasks when paused

---

## 🎯 Success Criteria

You'll know it's working when:

1. ✅ Dashboard loads with "🔴 Control Center" header
2. ✅ "Live" indicator shows green in top-right
3. ✅ 6 metric cards display real numbers
4. ✅ Employee cards have working toggle switches
5. ✅ "Open" button disables when employee is paused
6. ✅ Clicking toggle updates status instantly
7. ✅ Delete button shows confirmation and removes card
8. ✅ Activity timeline shows "Waiting for events..." or recent data

---

**All systems operational. Ready for testing! 🚀**

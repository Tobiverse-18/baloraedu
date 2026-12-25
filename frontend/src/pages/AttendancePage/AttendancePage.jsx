
import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react';

import { useNavigate, useParams } from 'react-router-dom';

import {
  ArrowLeft,
  CalendarDays,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock3,
  History,
  LoaderCircle,
  RefreshCw,
  Save,
  Search,
  Users,
  XCircle,
} from 'lucide-react';

import academicService from '../../services/academicService';
import attendanceService from '../../services/attendanceService';

import './AttendancePage.css';


const STATUS_OPTIONS = [
  { value: 'present', label: 'Present' },
  { value: 'absent', label: 'Absent' },
  { value: 'late', label: 'Late' },
  { value: 'excused', label: 'Excused' },
];


const HISTORY_STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'present', label: 'Present' },
  { value: 'absent', label: 'Absent' },
  { value: 'late', label: 'Late' },
  { value: 'excused', label: 'Excused' },
  { value: 'unrecorded', label: 'Unrecorded' },
];


const getLocalDate = () => {
  const now = new Date();

  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
};


const subtractDays = (dateString, days) => {
  const date = new Date(`${dateString}T12:00:00`);
  date.setDate(date.getDate() - days);

  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');

  return `${year}-${month}-${day}`;
};


const getArray = (response) => {
  if (Array.isArray(response)) return response;
  if (Array.isArray(response?.results)) return response.results;
  if (Array.isArray(response?.data)) return response.data;
  if (Array.isArray(response?.data?.results)) {
    return response.data.results;
  }

  return [];
};


const getErrorMessage = (error) => {
  const data = error?.response?.data;

  if (typeof data?.detail === 'string') {
    return data.detail;
  }

  if (typeof data?.date === 'string') {
    return data.date;
  }

  if (typeof data?.class_id === 'string') {
    return data.class_id;
  }

  if (typeof data?.session_id === 'string') {
    return data.session_id;
  }

  if (typeof data?.date_range === 'string') {
    return data.date_range;
  }

  if (data && typeof data === 'object') {
    const firstError = Object.values(data).flat()[0];

    if (typeof firstError === 'string') {
      return firstError;
    }
  }

  if (error?.response?.status === 403) {
    return 'You do not have permission to access this attendance feature.';
  }

  if (error?.response?.status === 404) {
    return 'The selected class or academic session could not be found.';
  }

  return error?.message || 'Something went wrong. Please try again.';
};


const getClassName = (schoolClass) => (
  schoolClass?.full_name ||
  schoolClass?.name ||
  schoolClass?.class_name ||
  schoolClass?.school_class_name ||
  'Unnamed class'
);


const getStudentName = (student) => (
  student?.student_name ||
  student?.full_name ||
  student?.name ||
  'Unnamed student'
);


const getInitials = (name) => (
  name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase()
);


const formatDate = (dateString) => {
  if (!dateString) return '—';

  return new Date(`${dateString}T12:00:00`).toLocaleDateString(
    'en-NG',
    {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }
  );
};


const formatWeekday = (dateString, weekday) => {
  if (weekday) return weekday;

  return new Date(`${dateString}T12:00:00`).toLocaleDateString(
    'en-NG',
    { weekday: 'long' }
  );
};


const formatStatus = (status) => {
  const labels = {
    present: 'Present',
    absent: 'Absent',
    late: 'Late',
    excused: 'Excused',
    unrecorded: 'Unrecorded',
  };

  return labels[status] || status || 'Unknown';
};


const AttendancePage = () => {
  const { schoolId } = useParams();
  const navigate = useNavigate();

  const [classes, setClasses] = useState([]);
  const [sessions, setSessions] = useState([]);

  const [selectedClass, setSelectedClass] = useState('');
  const [selectedSession, setSelectedSession] = useState('');
  const [attendanceDate, setAttendanceDate] = useState(getLocalDate());

  const [records, setRecords] = useState([]);

  const [loadingSetup, setLoadingSetup] = useState(true);
  const [loadingRoster, setLoadingRoster] = useState(false);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [searchTerm, setSearchTerm] = useState('');

  const [totalStudents, setTotalStudents] = useState(0);
  const [totalMarked, setTotalMarked] = useState(0);

  // Attendance page navigation.
  const [activeView, setActiveView] = useState('register');

  // Attendance history filters.
  const [historyStartDate, setHistoryStartDate] = useState(
    subtractDays(getLocalDate(), 30)
  );
  const [historyEndDate, setHistoryEndDate] = useState(getLocalDate());
  const [historyStatus, setHistoryStatus] = useState('');
  const [historyStudent, setHistoryStudent] = useState('');

  const [historyData, setHistoryData] = useState(null);
  const [historyStudents, setHistoryStudents] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [expandedDays, setExpandedDays] = useState({});


  const loadSetup = useCallback(async () => {
    setLoadingSetup(true);
    setError('');

    try {
      const [classesResponse, sessionsResponse] = await Promise.all([
        academicService.getClasses(schoolId),
        academicService.getSessions(schoolId),
      ]);

      const classList = getArray(classesResponse);
      const sessionList = getArray(sessionsResponse);

      const activeClasses = classList.filter(
        (item) => item.is_active !== false
      );

      setClasses(activeClasses);
      setSessions(sessionList);

      const currentSession =
        sessionList.find((item) => item.is_current) ||
        sessionList[0];

      if (activeClasses.length > 0) {
        setSelectedClass((previous) => (
          previous || String(activeClasses[0].id)
        ));
      }

      if (currentSession) {
        setSelectedSession((previous) => (
          previous || String(currentSession.id)
        ));
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoadingSetup(false);
    }
  }, [schoolId]);


  useEffect(() => {
    loadSetup();
  }, [loadSetup]);


  const selectedSessionData = useMemo(
    () => sessions.find(
      (session) => String(session.id) === String(selectedSession)
    ),
    [sessions, selectedSession]
  );


  useEffect(() => {
    if (
      !selectedSessionData?.start_date ||
      !selectedSessionData?.end_date
    ) {
      return;
    }

    const today = getLocalDate();

    const effectiveEnd =
      today < selectedSessionData.start_date
        ? selectedSessionData.start_date
        : today > selectedSessionData.end_date
          ? selectedSessionData.end_date
          : today;

    const proposedStart = subtractDays(effectiveEnd, 30);

    const effectiveStart =
      proposedStart < selectedSessionData.start_date
        ? selectedSessionData.start_date
        : proposedStart;

    setHistoryStartDate(effectiveStart);
    setHistoryEndDate(effectiveEnd);
  }, [selectedSessionData]);


  const selectedClassData = useMemo(
    () => classes.find(
      (item) => String(item.id) === String(selectedClass)
    ),
    [classes, selectedClass]
  );


  const loadRoster = useCallback(async () => {
    if (!schoolId || !selectedClass || !selectedSession || !attendanceDate) {
      return;
    }

    setLoadingRoster(true);
    setError('');
    setSuccess('');
    setSearchTerm('');

    try {
      const response = await attendanceService.getRoster(schoolId, {
        classId: selectedClass,
        sessionId: selectedSession,
        date: attendanceDate,
      });

      const roster = Array.isArray(response?.records)
        ? response.records
        : [];

      setRecords(
        roster.map((student) => ({
          ...student,
          status: student.status || '',
          remarks: student.remarks || '',
        }))
      );

      setTotalStudents(response?.total_students ?? roster.length);
      setTotalMarked(response?.total_marked ?? 0);
    } catch (err) {
      setRecords([]);
      setTotalStudents(0);
      setTotalMarked(0);
      setError(getErrorMessage(err));
    } finally {
      setLoadingRoster(false);
    }
  }, [
    schoolId,
    selectedClass,
    selectedSession,
    attendanceDate,
  ]);


  useEffect(() => {
    if (
      !loadingSetup &&
      activeView === 'register' &&
      selectedClass &&
      selectedSession &&
      attendanceDate
    ) {
      loadRoster();
    }
  }, [
    loadingSetup,
    activeView,
    selectedClass,
    selectedSession,
    attendanceDate,
    loadRoster,
  ]);


  const updateRecord = (enrollmentId, field, value) => {
    setRecords((previous) =>
      previous.map((record) =>
        record.enrollment_id === enrollmentId
          ? { ...record, [field]: value }
          : record
      )
    );

    setSuccess('');
  };


  const markAllPresent = () => {
    setRecords((previous) =>
      previous.map((record) => ({
        ...record,
        status: 'present',
      }))
    );

    setSuccess('');
  };


  const filteredRecords = useMemo(() => {
    const query = searchTerm.trim().toLowerCase();

    if (!query) return records;

    return records.filter((record) => {
      const name = getStudentName(record).toLowerCase();
      const admissionNumber = (
        record.admission_number || ''
      ).toLowerCase();

      return (
        name.includes(query) ||
        admissionNumber.includes(query)
      );
    });
  }, [records, searchTerm]);


  const counts = useMemo(() => ({
    present: records.filter(
      (record) => record.status === 'present'
    ).length,

    absent: records.filter(
      (record) => record.status === 'absent'
    ).length,

    late: records.filter(
      (record) => record.status === 'late'
    ).length,

    excused: records.filter(
      (record) => record.status === 'excused'
    ).length,

    unmarked: records.filter(
      (record) => !record.status
    ).length,
  }), [records]);


  const handleSave = async () => {
    if (records.length === 0) {
      setError('There are no students to mark attendance for.');
      return;
    }

    if (counts.unmarked > 0) {
      setError(
        `Please select an attendance status for all ${counts.unmarked} unmarked student(s).`
      );
      return;
    }

    setSaving(true);
    setError('');
    setSuccess('');

    const payload = {
      school_class_id: selectedClass,
      session_id: selectedSession,
      attendance_date: attendanceDate,
      records: records.map((record) => ({
        enrollment_id: record.enrollment_id,
        status: record.status,
        remarks: record.remarks || '',
      })),
    };

    try {
      const response = await attendanceService.markAttendance(
        schoolId,
        payload
      );

      await loadRoster();

      setSuccess(
        response?.detail || 'Attendance saved successfully.'
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };


  // Collect students visible in recorded and unrecorded history.
  const collectHistoryStudents = (responses) => {
    const uniqueStudents = new Map();

    responses.forEach((response) => {
      (response?.days || []).forEach((day) => {
        (day.records || []).forEach((record) => {
          if (!record.student_id) return;

          uniqueStudents.set(record.student_id, {
            id: record.student_id,
            name: record.student_name || 'Unnamed student',
            admissionNumber: record.admission_number || '',
          });
        });
      });
    });

    return Array.from(uniqueStudents.values()).sort(
      (a, b) => a.name.localeCompare(b.name)
    );
  };


  const loadHistory = useCallback(async () => {
    if (
      !schoolId ||
      !selectedClass ||
      !selectedSession ||
      !historyStartDate ||
      !historyEndDate
    ) {
      return;
    }

    if (historyStartDate > historyEndDate) {
      setError('The history start date cannot be after the end date.');
      return;
    }

    setLoadingHistory(true);
    setError('');
    setHistoryData(null);

    try {
      const baseFilters = {
        classId: selectedClass,
        sessionId: selectedSession,
        startDate: historyStartDate,
        endDate: historyEndDate,
      };

      const [recordedResponse, unrecordedResponse] = await Promise.all([
        attendanceService.getHistory(schoolId, baseFilters),
        attendanceService.getHistory(schoolId, {
          ...baseFilters,
          status: 'unrecorded',
        }),
      ]);

      const students = collectHistoryStudents([
        recordedResponse,
        unrecordedResponse,
      ]);

      setHistoryStudents(students);

      const displayResponse = (
        historyStatus || historyStudent
      )
        ? await attendanceService.getHistory(schoolId, {
            ...baseFilters,
            ...(historyStatus ? { status: historyStatus } : {}),
            ...(historyStudent ? { studentId: historyStudent } : {}),
          })
        : recordedResponse;

      setHistoryData(displayResponse);
      setExpandedDays({});
    } catch (err) {
      setHistoryData(null);
      setHistoryStudents([]);
      setError(getErrorMessage(err));
    } finally {
      setLoadingHistory(false);
    }
  }, [
    schoolId,
    selectedClass,
    selectedSession,
    historyStartDate,
    historyEndDate,
    historyStatus,
    historyStudent,
  ]);


  useEffect(() => {
    if (
      !loadingSetup &&
      activeView === 'history' &&
      selectedClass &&
      selectedSession
    ) {
      loadHistory();
    }
  }, [
    loadingSetup,
    activeView,
    selectedClass,
    selectedSession,
    loadHistory,
  ]);


  const toggleDay = (date) => {
    setExpandedDays((previous) => ({
      ...previous,
      [date]: !previous[date],
    }));
  };


  const summary = historyData?.summary || {};
  const historyRate = summary.attendance_rate;


  if (loadingSetup) {
    return (
      <div className="attendance-loading-page">
        <LoaderCircle className="attendance-spinner" size={30} />
        <p>Preparing attendance workspace...</p>
      </div>
    );
  }


  return (
    <div className="attendance-page">

      <div className="attendance-page-header">
        <button
          type="button"
          className="attendance-back-button"
          onClick={() => navigate(`/schools/${schoolId}`)}
        >
          <ArrowLeft size={17} />
          <span>Back to overview</span>
        </button>

        <div className="attendance-heading">
          <div>
            <span className="attendance-eyebrow">
              SCHOOL MANAGEMENT
            </span>

            <h1>Attendance Management</h1>

            <p>
              Record, review and manage student attendance.
            </p>
          </div>

          <button
            type="button"
            className="attendance-refresh-button"
            onClick={activeView === 'register' ? loadRoster : loadHistory}
            disabled={
              loadingRoster ||
              loadingHistory ||
              !selectedClass ||
              !selectedSession
            }
          >
            <RefreshCw
              size={16}
              className={
                loadingRoster || loadingHistory
                  ? 'attendance-spinning'
                  : ''
              }
            />
            Refresh
          </button>
        </div>
      </div>


      {error && (
        <div className="attendance-alert attendance-alert-error">
          <XCircle size={18} />
          <span>{error}</span>

          <button
            type="button"
            onClick={() => setError('')}
            aria-label="Dismiss error"
          >
            <XCircle size={16} />
          </button>
        </div>
      )}


      {success && (
        <div className="attendance-alert attendance-alert-success">
          <CheckCircle2 size={18} />
          <span>{success}</span>

          <button
            type="button"
            onClick={() => setSuccess('')}
            aria-label="Dismiss success message"
          >
            <XCircle size={16} />
          </button>
        </div>
      )}


      <div className="attendance-view-tabs">
        <button
          type="button"
          className={activeView === 'register' ? 'active' : ''}
          onClick={() => {
            setActiveView('register');
            setError('');
          }}
        >
          <CalendarDays size={17} />
          Attendance register
        </button>

        <button
          type="button"
          className={activeView === 'history' ? 'active' : ''}
          onClick={() => {
            setActiveView('history');
            setError('');
          }}
        >
          <History size={17} />
          Attendance history
        </button>
      </div>


      <section className="attendance-filter-panel">
        <div className="attendance-panel-heading">
          <div className="attendance-panel-icon">
            <CalendarDays size={19} />
          </div>

          <div>
            <h2>
              {activeView === 'register'
                ? 'Attendance register'
                : 'Attendance history'}
            </h2>

            <p>
              Select the class and academic session you want to work with.
            </p>
          </div>
        </div>

        <div className="attendance-filters attendance-shared-filters">

          <div className="attendance-field">
            <label htmlFor="attendance-class">Class</label>

            <select
              id="attendance-class"
              value={selectedClass}
              onChange={(event) => setSelectedClass(event.target.value)}
              disabled={classes.length === 0}
            >
              <option value="">Select class</option>

              {classes.map((schoolClass) => (
                <option key={schoolClass.id} value={schoolClass.id}>
                  {getClassName(schoolClass)}
                </option>
              ))}
            </select>
          </div>


          <div className="attendance-field">
            <label htmlFor="attendance-session">
              Academic session
            </label>

            <select
              id="attendance-session"
              value={selectedSession}
              onChange={(event) => setSelectedSession(event.target.value)}
              disabled={sessions.length === 0}
            >
              <option value="">Select session</option>

              {sessions.map((session) => (
                <option key={session.id} value={session.id}>
                  {session.name}
                  {session.is_current ? ' (Current)' : ''}
                </option>
              ))}
            </select>
          </div>

          {activeView === 'register' && (
            <div className="attendance-field">
              <label htmlFor="attendance-date">Attendance date</label>

              <input
                id="attendance-date"
                type="date"
                value={attendanceDate}
                min={selectedSessionData?.start_date || undefined}
                max={selectedSessionData?.end_date || undefined}
                onChange={(event) => setAttendanceDate(event.target.value)}
              />
            </div>
          )}

        </div>

        {classes.length === 0 && (
          <p className="attendance-filter-note">
            No active classes were found. Set up your classes before
            recording attendance.
          </p>
        )}

        {sessions.length === 0 && (
          <p className="attendance-filter-note">
            No academic sessions were found. Create an academic session
            before recording attendance.
          </p>
        )}
      </section>


      {activeView === 'register' ? (
        <>
          <section className="attendance-summary-grid">

            <div className="attendance-summary-card">
              <div className="attendance-summary-icon summary-total">
                <Users size={19} />
              </div>

              <div>
                <span>Total students</span>
                <strong>{totalStudents}</strong>
              </div>
            </div>


            <div className="attendance-summary-card">
              <div className="attendance-summary-icon summary-present">
                <CheckCircle2 size={19} />
              </div>

              <div>
                <span>Present</span>
                <strong>{counts.present}</strong>
              </div>
            </div>


            <div className="attendance-summary-card">
              <div className="attendance-summary-icon summary-absent">
                <XCircle size={19} />
              </div>

              <div>
                <span>Absent</span>
                <strong>{counts.absent}</strong>
              </div>
            </div>


            <div className="attendance-summary-card">
              <div className="attendance-summary-icon summary-late">
                <Clock3 size={19} />
              </div>

              <div>
                <span>Late</span>
                <strong>{counts.late}</strong>
              </div>
            </div>


            <div className="attendance-summary-card">
              <div className="attendance-summary-icon summary-marked">
                <Check size={19} />
              </div>

              <div>
                <span>Previously saved</span>
                <strong>{totalMarked}</strong>
              </div>
            </div>

          </section>


          <section className="attendance-register-panel">

            <div className="attendance-register-header">
              <div>
                <h2>Student register</h2>

                <p>
                  {selectedClassData
                    ? getClassName(selectedClassData)
                    : 'Select a class'}
                  {' · '}
                  {selectedSessionData?.name || 'Select a session'}
                </p>
              </div>

              <div className="attendance-register-actions">
                <button
                  type="button"
                  className="attendance-mark-all-button"
                  onClick={markAllPresent}
                  disabled={records.length === 0 || loadingRoster}
                >
                  <Check size={16} />
                  Mark all present
                </button>
              </div>
            </div>


            <div className="attendance-table-toolbar">
              <div className="attendance-search">
                <Search size={17} />

                <input
                  type="search"
                  placeholder="Search by student name or admission number..."
                  value={searchTerm}
                  onChange={(event) => setSearchTerm(event.target.value)}
                />
              </div>

              <span className="attendance-student-count">
                {records.length} student{records.length === 1 ? '' : 's'}
              </span>
            </div>


            {loadingRoster ? (
              <div className="attendance-table-loading">
                <LoaderCircle size={27} className="attendance-spinner" />
                <p>Loading student register...</p>
              </div>
            ) : records.length === 0 ? (
              <div className="attendance-empty-state">
                <div className="attendance-empty-icon">
                  <Users size={25} />
                </div>

                <h3>No students found</h3>

                <p>
                  There are no active student enrollments for this class
                  and academic session, or no class has been selected.
                </p>
              </div>
            ) : filteredRecords.length === 0 ? (
              <div className="attendance-empty-state">
                <Search size={25} />
                <h3>No matching students</h3>
                <p>Try another name or admission number.</p>
              </div>
            ) : (
              <div className="attendance-table-wrapper">
                <table className="attendance-table">
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Admission number</th>
                      <th>Attendance status</th>
                      <th>Remarks</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredRecords.map((record, index) => {
                      const studentName = getStudentName(record);

                      return (
                        <tr key={record.enrollment_id}>
                          <td>
                            <div className="attendance-student-cell">
                              <div className="attendance-avatar">
                                {getInitials(studentName)}
                              </div>

                              <div className="attendance-student-details">
                                <strong>{studentName}</strong>
                                <span>
                                  Student {String(index + 1).padStart(2, '0')}
                                </span>
                              </div>
                            </div>
                          </td>

                          <td>
                            <span className="attendance-admission-number">
                              {record.admission_number || '—'}
                            </span>
                          </td>

                          <td>
                            <select
                              className={`attendance-status-select ${
                                record.status
                                  ? `status-${record.status}`
                                  : 'status-unselected'
                              }`}
                              value={record.status}
                              onChange={(event) =>
                                updateRecord(
                                  record.enrollment_id,
                                  'status',
                                  event.target.value
                                )
                              }
                            >
                              <option value="">Select status</option>

                              {STATUS_OPTIONS.map((option) => (
                                <option
                                  key={option.value}
                                  value={option.value}
                                >
                                  {option.label}
                                </option>
                              ))}
                            </select>
                          </td>

                          <td>
                            <input
                              type="text"
                              className="attendance-remarks-input"
                              placeholder="Optional remarks"
                              value={record.remarks}
                              onChange={(event) =>
                                updateRecord(
                                  record.enrollment_id,
                                  'remarks',
                                  event.target.value
                                )
                              }
                            />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}


            <div className="attendance-register-footer">
              <div className="attendance-footer-info">
                {records.length > 0 && (
                  <>
                    <span>
                      {records.length - counts.unmarked} of {records.length}
                      {' '}students assigned a status
                    </span>

                    {counts.unmarked > 0 && (
                      <span className="attendance-unmarked-warning">
                        {counts.unmarked} still unmarked
                      </span>
                    )}
                  </>
                )}
              </div>

              <button
                type="button"
                className="attendance-save-button"
                onClick={handleSave}
                disabled={
                  saving ||
                  loadingRoster ||
                  records.length === 0 ||
                  counts.unmarked > 0
                }
              >
                {saving ? (
                  <>
                    <LoaderCircle
                      size={17}
                      className="attendance-spinning"
                    />
                    Saving attendance...
                  </>
                ) : (
                  <>
                    <Save size={17} />
                    Save attendance
                  </>
                )}
              </button>
            </div>

          </section>
        </>
      ) : (
        <>
          <section className="attendance-history-filter-panel">
            <div className="attendance-history-filter-heading">
              <div>
                <h2>Review attendance records</h2>
                <p>
                  Choose a date range and narrow the results when needed.
                </p>
              </div>
            </div>

            <div className="attendance-history-filters">

              <div className="attendance-field">
                <label htmlFor="history-start-date">Start date</label>
                <input
                  id="history-start-date"
                  type="date"
                  value={historyStartDate}
                  min={selectedSessionData?.start_date || undefined}
                  max={historyEndDate}
                  onChange={(event) => setHistoryStartDate(event.target.value)}
                />
              </div>

              <div className="attendance-field">
                <label htmlFor="history-end-date">End date</label>
                <input
                  id="history-end-date"
                  type="date"
                  value={historyEndDate}
                  min={historyStartDate}
                  max={selectedSessionData?.end_date || undefined}
                  onChange={(event) => setHistoryEndDate(event.target.value)}
                />
              </div>

              <div className="attendance-field">
                <label htmlFor="history-status">Attendance status</label>
                <select
                  id="history-status"
                  value={historyStatus}
                  onChange={(event) => setHistoryStatus(event.target.value)}
                >
                  {HISTORY_STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="attendance-field">
                <label htmlFor="history-student">Student</label>
                <select
                  id="history-student"
                  value={historyStudent}
                  onChange={(event) => setHistoryStudent(event.target.value)}
                >
                  <option value="">All accessible students</option>

                  {historyStudents.map((student) => (
                    <option key={student.id} value={student.id}>
                      {student.name}
                      {student.admissionNumber
                        ? ` (${student.admissionNumber})`
                        : ''}
                    </option>
                  ))}
                </select>
              </div>

            </div>

            <div className="attendance-history-filter-actions">
              <span>
                {selectedClassData
                  ? getClassName(selectedClassData)
                  : 'No class selected'}
                {' · '}
                {selectedSessionData?.name || 'No session selected'}
              </span>

              <button
                type="button"
                className="attendance-save-button"
                onClick={loadHistory}
                disabled={
                  loadingHistory ||
                  !selectedClass ||
                  !selectedSession ||
                  !historyStartDate ||
                  !historyEndDate
                }
              >
                {loadingHistory ? (
                  <>
                    <LoaderCircle
                      size={16}
                      className="attendance-spinning"
                    />
                    Loading history...
                  </>
                ) : (
                  <>
                    <Search size={16} />
                    Apply filters
                  </>
                )}
              </button>
            </div>
          </section>


          {loadingHistory ? (
            <div className="attendance-history-loading">
              <LoaderCircle
                size={29}
                className="attendance-spinner"
              />
              <p>Retrieving attendance history...</p>
            </div>
          ) : historyData ? (
            <>
              <section className="attendance-history-summary">

                <div className="attendance-history-summary-card">
                  <span>Students</span>
                  <strong>{summary.total_students ?? 0}</strong>
                  <small>In selected class history</small>
                </div>

                <div className="attendance-history-summary-card">
                  <span>Expected school days</span>
                  <strong>{summary.expected_school_days ?? 0}</strong>
                  <small>Instructional days only</small>
                </div>

                <div className="attendance-history-summary-card">
                  <span>Present</span>
                  <strong className="history-present">
                    {summary.present ?? 0}
                  </strong>
                  <small>Recorded as present</small>
                </div>

                <div className="attendance-history-summary-card">
                  <span>Absent</span>
                  <strong className="history-absent">
                    {summary.absent ?? 0}
                  </strong>
                  <small>Recorded as absent</small>
                </div>

                <div className="attendance-history-summary-card">
                  <span>Late</span>
                  <strong className="history-late">
                    {summary.late ?? 0}
                  </strong>
                  <small>Recorded as late</small>
                </div>

                <div className="attendance-history-summary-card">
                  <span>Excused</span>
                  <strong className="history-excused">
                    {summary.excused ?? 0}
                  </strong>
                  <small>Excluded from rate</small>
                </div>

                <div className="attendance-history-summary-card">
                  <span>Unrecorded</span>
                  <strong className="history-unrecorded">
                    {summary.unrecorded ?? 0}
                  </strong>
                  <small>Not marked, not absent</small>
                </div>

                <div className="attendance-history-summary-card attendance-rate-card">
                  <span>Attendance rate</span>
                  <strong>
                    {historyRate === null || historyRate === undefined
                      ? '—'
                      : `${historyRate}%`}
                  </strong>
                  <small>Present + late against present + absent + late</small>
                </div>

              </section>


              <section className="attendance-history-panel">

                <div className="attendance-history-panel-header">
                  <div>
                    <h2>Daily attendance records</h2>
                    <p>
                      {formatDate(historyData.start_date)}
                      {' — '}
                      {formatDate(historyData.end_date)}
                    </p>
                  </div>

                  <span className="attendance-history-day-count">
                    {historyData.days?.length || 0} instructional day(s)
                  </span>
                </div>


                {!historyData.days || historyData.days.length === 0 ? (
                  <div className="attendance-empty-state">
                    <CalendarDays size={28} />
                    <h3>No instructional days found</h3>
                    <p>
                      There are no school days in the selected date range.
                      Weekends, holidays and school closures are excluded.
                    </p>
                  </div>
                ) : (
                  <div className="attendance-history-day-list">
                    {historyData.days.map((day) => {
                      const isExpanded = Boolean(expandedDays[day.date]);
                      const dayCounts = day.counts || {};

                      return (
                        <article
                          className="attendance-history-day"
                          key={day.date}
                        >
                          <button
                            type="button"
                            className="attendance-history-day-toggle"
                            onClick={() => toggleDay(day.date)}
                            aria-expanded={isExpanded}
                          >
                            <div className="attendance-history-day-date">
                              <div className="attendance-history-calendar-icon">
                                <CalendarDays size={19} />
                              </div>

                              <div>
                                <strong>
                                  {formatDate(day.date)}
                                </strong>
                                <span>
                                  {formatWeekday(day.date, day.weekday)}
                                  {day.event?.title
                                    ? ` · ${day.event.title}`
                                    : ''}
                                </span>
                              </div>
                            </div>

                            <div className="attendance-history-day-stats">
                              <span className="history-stat-present">
                                {dayCounts.present || 0} present
                              </span>

                              <span className="history-stat-absent">
                                {dayCounts.absent || 0} absent
                              </span>

                              <span className="history-stat-late">
                                {dayCounts.late || 0} late
                              </span>

                              <span className="history-stat-unrecorded">
                                {dayCounts.unrecorded || 0} unrecorded
                              </span>

                              {isExpanded ? (
                                <ChevronUp size={18} />
                              ) : (
                                <ChevronDown size={18} />
                              )}
                            </div>
                          </button>


                          {isExpanded && (
                            <div className="attendance-history-records">
                              {!day.records || day.records.length === 0 ? (
                                <div className="attendance-history-no-records">
                                  No individual records match the selected
                                  filters for this day.
                                </div>
                              ) : (
                                <div className="attendance-table-wrapper">
                                  <table className="attendance-table attendance-history-table">
                                    <thead>
                                      <tr>
                                        <th>Student</th>
                                        <th>Admission number</th>
                                        <th>Status</th>
                                        <th>Remarks</th>
                                        <th>Marked by</th>
                                      </tr>
                                    </thead>

                                    <tbody>
                                      {day.records.map((record) => (
                                        <tr key={`${day.date}-${record.enrollment_id}`}>
                                          <td>
                                            <div className="attendance-student-cell">
                                              <div className="attendance-avatar">
                                                {getInitials(
                                                  record.student_name || 'Student'
                                                )}
                                              </div>

                                              <div className="attendance-student-details">
                                                <strong>
                                                  {record.student_name}
                                                </strong>
                                              </div>
                                            </div>
                                          </td>

                                          <td>
                                            <span className="attendance-admission-number">
                                              {record.admission_number || '—'}
                                            </span>
                                          </td>

                                          <td>
                                            <span
                                              className={`attendance-history-status status-${record.status}`}
                                            >
                                              {formatStatus(record.status)}
                                            </span>
                                          </td>

                                          <td>
                                            {record.remarks || '—'}
                                          </td>

                                          <td>
                                            {record.marked_by || '—'}
                                          </td>
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                              )}
                            </div>
                          )}
                        </article>
                      );
                    })}
                  </div>
                )}

              </section>
            </>
          ) : (
            <div className="attendance-history-empty">
              <History size={29} />
              <h3>Attendance history</h3>
              <p>
                Select a class, session and date range to review
                historical attendance records.
              </p>
            </div>
          )}
        </>
      )}

    </div>
  );
};


export default AttendancePage;

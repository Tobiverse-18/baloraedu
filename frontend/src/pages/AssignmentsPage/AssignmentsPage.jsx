import { useCallback, useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  ClipboardList,
  Upload,
  ImagePlus,
  X,
  LoaderCircle,
  AlertCircle,
  CheckCircle2,
  CalendarDays,
  RefreshCw,
} from 'lucide-react';

import academicService from '../../services/academicService';
import assignmentService from '../../services/assignmentService';

import './AssignmentsPage.css';

function getArray(response) {
  const payload = response?.data ?? response;

  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.results)) return payload.results;
  if (Array.isArray(payload?.data)) return payload.data;

  return [];
}

function getErrorMessage(error) {
  const data = error.response?.data;

  if (data?.detail) return data.detail;

  if (data && typeof data === 'object') {
    const firstError = Object.values(data).flat()[0];

    if (typeof firstError === 'string') return firstError;
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to manage assignments.';
  }

  return 'Something went wrong. Please try again.';
}

function formatDate(dateString) {
  if (!dateString) return 'Date unavailable';

  const date = new Date(dateString);

  if (Number.isNaN(date.getTime())) {
    return 'Date unavailable';
  }

  return date.toLocaleDateString('en-NG', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

function AssignmentsPage() {
  const { schoolId } = useParams();
  const fileInputRef = useRef(null);

  const [classLevels, setClassLevels] = useState([]);
  const [assignments, setAssignments] = useState([]);

  const [selectedClassLevel, setSelectedClassLevel] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [pageError, setPageError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setPageError('');

      const [levelsResponse, assignmentsResponse] = await Promise.all([
        academicService.getClassLevels(schoolId),
        assignmentService.getAssignments(schoolId),
      ]);

      const levels = getArray(levelsResponse).filter(
        (level) => level.is_active
      );

      setClassLevels(levels);
      setAssignments(getArray(assignmentsResponse));
    } catch (error) {
      setPageError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl('');
      return undefined;
    }

    const objectUrl = URL.createObjectURL(selectedFile);
    setPreviewUrl(objectUrl);

    return () => URL.revokeObjectURL(objectUrl);
  }, [selectedFile]);

  const handleFileChange = (event) => {
    const file = event.target.files?.[0];

    if (!file) return;

    if (!file.type.startsWith('image/')) {
      setPageError('Please select a valid image file.');
      event.target.value = '';
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setPageError('The image must not exceed 10 MB.');
      event.target.value = '';
      return;
    }

    setPageError('');
    setSuccessMessage('');
    setSelectedFile(file);
  };

  const clearSelectedFile = () => {
    setSelectedFile(null);

    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (!selectedClassLevel) {
      setPageError('Please select a class level.');
      return;
    }

    if (!selectedFile) {
      setPageError('Please upload an assignment image.');
      return;
    }

    try {
      setSaving(true);
      setPageError('');
      setSuccessMessage('');

      const formData = new FormData();

      formData.append('class_level', selectedClassLevel);
      formData.append('image', selectedFile);

      await assignmentService.createAssignment(schoolId, formData);

      setSuccessMessage('Assignment uploaded successfully.');
      setSelectedClassLevel('');
      clearSelectedFile();

      await loadData();
    } catch (error) {
      setPageError(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="assignments-page">
      <div className="assignments-page-heading">
        <div>
          <div className="assignments-eyebrow">
            <span />
            LEARNING MANAGEMENT
          </div>

          <h1>Assignments</h1>

          <p>
            Share picture-based assignments with students in their
            respective class levels.
          </p>
        </div>

        <div className="assignments-heading-icon">
          <ClipboardList size={27} />
        </div>
      </div>

      {pageError && (
        <div className="assignments-alert assignments-alert-error">
          <AlertCircle size={19} />
          <span>{pageError}</span>

          <button
            type="button"
            onClick={() => setPageError('')}
            aria-label="Dismiss error"
          >
            <X size={17} />
          </button>
        </div>
      )}

      {successMessage && (
        <div className="assignments-alert assignments-alert-success">
          <CheckCircle2 size={19} />
          <span>{successMessage}</span>
        </div>
      )}

      <section className="assignment-upload-card">
        <div className="assignment-section-heading">
          <div className="assignment-section-icon">
            <ImagePlus size={21} />
          </div>

          <div>
            <h2>Upload an assignment</h2>
            <p>
              Choose the class level and upload the assignment image.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="assignment-form-group">
            <label htmlFor="assignment-class-level">
              Class level
            </label>

            <select
              id="assignment-class-level"
              value={selectedClassLevel}
              onChange={(event) =>
                setSelectedClassLevel(event.target.value)
              }
              disabled={saving || loading}
              required
            >
              <option value="">Select a class level</option>

              {classLevels.map((level) => (
                <option key={level.id} value={level.id}>
                  {level.name}
                </option>
              ))}
            </select>

            <small>
              All sections under the selected class level will receive
              this assignment. For example, Primary 1 includes Primary
              1A and Primary 1B.
            </small>
          </div>

          <div className="assignment-form-group">
            <label>Assignment image</label>

            {!previewUrl ? (
              <button
                type="button"
                className="assignment-upload-area"
                onClick={() => fileInputRef.current?.click()}
                disabled={saving}
              >
                <span className="assignment-upload-icon">
                  <Upload size={25} />
                </span>

                <strong>Click to upload an image</strong>
                <span>PNG, JPG or JPEG · Maximum 10 MB</span>
              </button>
            ) : (
              <div className="assignment-preview">
                <img src={previewUrl} alt="Assignment preview" />

                <button
                  type="button"
                  onClick={clearSelectedFile}
                  aria-label="Remove selected image"
                  disabled={saving}
                >
                  <X size={18} />
                </button>

                <span>{selectedFile?.name}</span>
              </div>
            )}

            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              hidden
            />
          </div>

          <div className="assignment-form-actions">
            <button
              type="submit"
              className="assignment-submit-button"
              disabled={saving || loading}
            >
              {saving ? (
                <>
                  <LoaderCircle size={18} className="assignment-spin" />
                  Uploading...
                </>
              ) : (
                <>
                  <Upload size={18} />
                  Publish assignment
                </>
              )}
            </button>
          </div>
        </form>
      </section>

      <section className="assignment-list-section">
        <div className="assignment-list-heading">
          <div>
            <h2>Published assignments</h2>
            <p>
              Assignments already shared with your students.
            </p>
          </div>

          <button
            type="button"
            className="assignment-refresh-button"
            onClick={loadData}
            disabled={loading}
            title="Refresh assignments"
          >
            <RefreshCw
              size={17}
              className={loading ? 'assignment-spin' : ''}
            />
            Refresh
          </button>
        </div>

        {loading ? (
          <div className="assignment-page-state">
            <LoaderCircle size={29} className="assignment-spin" />
            <p>Loading assignments...</p>
          </div>
        ) : assignments.length === 0 ? (
          <div className="assignment-page-state">
            <div className="assignment-empty-icon">
              <ClipboardList size={28} />
            </div>

            <h3>No assignments yet</h3>
            <p>
              Uploaded assignments will appear here.
            </p>
          </div>
        ) : (
          <div className="assignment-gallery">
            {assignments.map((assignment) => (
              <article
                className="assignment-card"
                key={assignment.id}
              >
                <div className="assignment-card-image">
                  <img
                    src={assignment.image}
                    alt={`Assignment for ${assignment.class_level_name}`}
                    loading="lazy"
                  />
                </div>

                <div className="assignment-card-details">
                  <strong>
                    {assignment.class_level_name || 'Class assignment'}
                  </strong>

                  <span>
                    <CalendarDays size={15} />
                    {formatDate(assignment.created_at)}
                  </span>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default AssignmentsPage;
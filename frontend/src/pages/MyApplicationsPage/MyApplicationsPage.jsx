import { useEffect, useState } from 'react';
import applicationService from '../../services/applicationService';
import './MyApplicationsPage.css';

function MyApplicationsPage() {
    const [applications, setApplications] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let isMounted = true;

        const loadApplications = async () => {
            try {
                const data = await applicationService.getMyApplications();

                if (isMounted) {
                    setApplications(data);
                }
            } catch (err) {
                if (isMounted) {
                    setError(
                        err.response?.data?.detail ||
                        'Unable to load your applications. Please try again.'
                    );
                }
            } finally {
                if (isMounted) {
                    setLoading(false);
                }
            }
        };

        loadApplications();

        return () => {
            isMounted = false;
        };
    }, []);

    const formatDate = (date) => {
        if (!date) return 'Not available';

        return new Date(date).toLocaleDateString(undefined, {
            day: 'numeric',
            month: 'short',
            year: 'numeric',
        });
    };

    const getStatusClass = (status) => {
        return `application-status status-${status}`;
    };

    if (loading) {
        return (
            <main className="my-applications-page">
                <div className="applications-loading">
                    Loading your applications...
                </div>
            </main>
        );
    }

    return (
        <main className="my-applications-page">
            <header className="applications-header">
                <div>
                    <span className="applications-eyebrow">
                        APPLICATION CENTRE
                    </span>
                    <h1>My Applications</h1>
                    <p>
                        Track your membership applications across BaloraEdu schools.
                    </p>
                </div>

                <div className="applications-count">
                    <strong>{applications.length}</strong>
                    <span>Total Applications</span>
                </div>
            </header>

            {error && (
                <div className="applications-error" role="alert">
                    {error}
                </div>
            )}

            {!error && applications.length === 0 && (
                <section className="applications-empty">
                    <div className="empty-icon">📄</div>
                    <h2>No applications yet</h2>
                    <p>
                        When you apply to join a school, your application
                        and its status will appear here.
                    </p>
                </section>
            )}

            {applications.length > 0 && (
                <section className="applications-list">
                    {applications.map((application) => (
                        <article
                            className="application-card"
                            key={application.id}
                        >
                            <div className="application-card-top">
                                <div>
                                    <h2>{application.school_name}</h2>
                                    <p>
                                        Requested role:{' '}
                                        <strong>
                                            {application.requested_role
                                                .replaceAll('_', ' ')
                                                .replace(/\b\w/g, (char) =>
                                                    char.toUpperCase()
                                                )}
                                        </strong>
                                    </p>
                                </div>

                                <span
                                    className={getStatusClass(
                                        application.status
                                    )}
                                >
                                    {application.status}
                                </span>
                            </div>

                            <div className="application-details">
                                <div>
                                    <span>Submitted</span>
                                    <strong>
                                        {formatDate(application.created_at)}
                                    </strong>
                                </div>

                                <div>
                                    <span>Reviewed</span>
                                    <strong>
                                        {formatDate(application.reviewed_at)}
                                    </strong>
                                </div>
                            </div>

                            {application.review_note && (
                                <div className="application-review-note">
                                    <strong>Review note</strong>
                                    <p>{application.review_note}</p>
                                </div>
                            )}
                        </article>
                    ))}
                </section>
            )}
        </main>
    );
}

export default MyApplicationsPage;
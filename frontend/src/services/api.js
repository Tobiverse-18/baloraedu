
import axios from 'axios';
import tokenStorage from './tokenStorage';
import schoolSelectionStorage from './schoolSelectionStorage';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

// Attach authentication and school-role context.
api.interceptors.request.use(
  (config) => {
    const accessToken = tokenStorage.getAccessToken();

    if (accessToken) {
      config.headers.Authorization = `Bearer ${accessToken}`;
    }

    const selectedSchoolId = schoolSelectionStorage.getSchoolId();
    const selectedRole = schoolSelectionStorage.getRole();

    // Only attach the role to requests for the selected school.
    const requestUrl = config.url || '';
    const schoolMatch = requestUrl.match(
      /\/schools\/([^/?#]+)(?:\/|$)/
    );

    if (
      selectedSchoolId &&
      selectedRole &&
      schoolMatch &&
      schoolMatch[1] === String(selectedSchoolId)
    ) {
      config.headers['X-School-Role'] = selectedRole;
    } else {
      delete config.headers['X-School-Role'];
    }

    return config;
  },
  (error) => Promise.reject(error)
);

let refreshPromise = null;

// Refresh expired access tokens.
api.interceptors.response.use(
  (response) => response,

  async (error) => {
    const originalRequest = error.config;

    if (!originalRequest || error.response?.status !== 401) {
      return Promise.reject(error);
    }

    const excludedEndpoints = [
      '/accounts/login/',
      '/accounts/register/',
      '/accounts/refresh/',
    ];

    const isExcludedEndpoint = excludedEndpoints.some((endpoint) =>
      originalRequest.url?.includes(endpoint)
    );

    if (isExcludedEndpoint || originalRequest._retry) {
      return Promise.reject(error);
    }

    const refreshToken = tokenStorage.getRefreshToken();

    if (!refreshToken) {
      tokenStorage.clearTokens();
      schoolSelectionStorage.clearSelection();
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      if (!refreshPromise) {
        refreshPromise = axios
          .post(
            `${api.defaults.baseURL}/accounts/refresh/`,
            { refresh: refreshToken },
            {
              headers: {
                'Content-Type': 'application/json',
              },
              timeout: 15000,
            }
          )
          .then((response) => {
            tokenStorage.setTokens(response.data);
            return response.data.access;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      const newAccessToken = await refreshPromise;

      originalRequest.headers.Authorization =
        `Bearer ${newAccessToken}`;

      return api(originalRequest);
    } catch (refreshError) {
      tokenStorage.clearTokens();
      schoolSelectionStorage.clearSelection();
      return Promise.reject(refreshError);
    }
  }
);

export default api;

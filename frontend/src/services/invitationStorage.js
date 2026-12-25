
const INVITATION_TOKEN_KEY = 'balora_pending_invitation_token';

const invitationStorage = {
  getToken() {
    return sessionStorage.getItem(INVITATION_TOKEN_KEY);
  },

  setToken(token) {
    if (token) {
      sessionStorage.setItem(INVITATION_TOKEN_KEY, token);
    }
  },

  clearToken() {
    sessionStorage.removeItem(INVITATION_TOKEN_KEY);
  },
};

export default invitationStorage;

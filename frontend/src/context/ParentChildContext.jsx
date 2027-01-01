
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';

import schoolService from '../services/schoolService';

const ParentChildContext = createContext(null);

function getList(response) {
  if (Array.isArray(response)) {
    return response;
  }

  if (Array.isArray(response?.results)) {
    return response.results;
  }

  return [];
}

export function ParentChildProvider({ schoolId, children: content }) {
  const [childrenList, setChildrenList] = useState([]);
  const [relationships, setRelationships] = useState([]);
  const [selectedChildId, setSelectedChildId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const storageKey = `balora_parent_selected_child_${schoolId}`;

  const loadChildren = useCallback(async () => {
    if (!schoolId) {
      setChildrenList([]);
      setRelationships([]);
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError('');

      const [childrenResponse, relationshipsResponse] =
        await Promise.all([
          schoolService.getParentChildren(schoolId),
          schoolService.getParentGuardianRelationships(schoolId),
        ]);

      const childrenData = getList(childrenResponse);
      const relationshipsData = getList(relationshipsResponse);

      setChildrenList(childrenData);
      setRelationships(relationshipsData);

      const savedChildId = localStorage.getItem(storageKey);

      const savedChildExists = childrenData.some(
        (child) => String(child.id) === String(savedChildId)
      );

      if (savedChildExists) {
        setSelectedChildId(savedChildId);
      } else if (childrenData.length > 0) {
        setSelectedChildId(String(childrenData[0].id));
        localStorage.setItem(
          storageKey,
          String(childrenData[0].id)
        );
      } else {
        setSelectedChildId(null);
        localStorage.removeItem(storageKey);
      }
    } catch (err) {
      console.error('Failed to load parent children:', err);

      setError(
        err.response?.data?.detail ||
        'We could not load your children. Please try again.'
      );

      setChildrenList([]);
      setRelationships([]);
      setSelectedChildId(null);
    } finally {
      setLoading(false);
    }
  }, [schoolId, storageKey]);

  useEffect(() => {
    loadChildren();
  }, [loadChildren]);

  const selectedChild = useMemo(
    () =>
      childrenList.find(
        (child) => String(child.id) === String(selectedChildId)
      ) || null,
    [childrenList, selectedChildId]
  );

  const selectChild = useCallback(
    (child) => {
      if (!child?.id) return;

      const childExists = childrenList.some(
        (item) => String(item.id) === String(child.id)
      );

      if (!childExists) return;

      const childId = String(child.id);

      setSelectedChildId(childId);
      localStorage.setItem(storageKey, childId);
    },
    [childrenList, storageKey]
  );

  const getChildRelationship = useCallback(
    (studentId) =>
      relationships.find(
        (item) => String(item.student) === String(studentId)
      ) || null,
    [relationships]
  );

  const value = useMemo(
    () => ({
      children: childrenList,
      relationships,
      selectedChild,
      selectedChildId,
      selectChild,
      getChildRelationship,
      loading,
      error,
      refreshChildren: loadChildren,
    }),
    [
      childrenList,
      relationships,
      selectedChild,
      selectedChildId,
      selectChild,
      getChildRelationship,
      loading,
      error,
      loadChildren,
    ]
  );

  return (
    <ParentChildContext.Provider value={value}>
      {content}
    </ParentChildContext.Provider>
  );
}

export function useParentChild() {
  const context = useContext(ParentChildContext);

  if (!context) {
    throw new Error(
      'useParentChild must be used inside ParentChildProvider.'
    );
  }

  return context;
}

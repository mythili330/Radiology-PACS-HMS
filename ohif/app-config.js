window.config = {
  routerBasename: '/',
  showStudyList: false,

  dataSources: [
    {
      sourceName: 'dicomweb',
      configuration: {
        friendlyName: 'Orthanc DICOMWeb',
        name: 'dicomweb',
        wadoUriRoot: 'http://localhost:8042/wado',
        qidoRoot: 'http://localhost:8042/dicom-web',
        wadoRoot: 'http://localhost:8042/dicom-web',
        qidoSupportsIncludeField: true,
        imageRendering: 'wadors',
        thumbnailRendering: 'wadors',
        enableStudyLazyLoad: true,
        supportsFuzzyMatching: false,
        supportsWildcard: false,
      },
    },
  ],

  defaultDataSourceName: 'dicomweb',

  extensions: [],
  modes: [],
};
# Spec Delta

## MODIFIED Requirements

### Requirement: No mock mode in a deployed build

A build with API mocking on MUST NOT also name an API URL, and the deployed site MUST NOT contain the API mocking library or the mock data banner.

#### Scenario: Mocking with an API URL

- **WHEN** a build is made with API mocking on and an API URL set
- **THEN** the build fails

#### Scenario: The deployed build

- **WHEN** `frontend/Dockerfile` builds the site's image
- **THEN** the image build fails if any file in the build contains the API mocking library's worker or the mock data banner's text

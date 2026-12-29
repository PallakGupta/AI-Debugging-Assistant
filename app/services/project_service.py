from sqlalchemy.orm import Session

from app.db.models.project import Project
from app.schemas.project import ProjectCreate


class ProjectService:

    @staticmethod
    def create_project(
        db: Session,
        owner_id: int,
        project: ProjectCreate,
    ):

        db_project = Project(
            name=project.name,
            description=project.description,
            language=project.language,
            framework=project.framework,
            repository_url=(
                str(project.repository_url)
                if project.repository_url
                else None
            ),
            owner_id=owner_id,
        )

        db.add(db_project)
        db.commit()
        db.refresh(db_project)

        return db_project

    @staticmethod
    def get_projects(
        db: Session,
        owner_id: int,
    ):
        return (
            db.query(Project)
            .filter(Project.owner_id == owner_id)
            .all()
        )